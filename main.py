import time
from zoneinfo import ZoneInfo
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

BASE_URL = 'https://www.yourtv.com.au'
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/155.0.0.0 Safari/537.36 OPR/139.0.0.0"
    )
}
TZ = ZoneInfo("Australia/Sydney")

def get_day_dates():
  """Maps YourTV day strings to actual calendar dates in Sydney time."""
  now = datetime.now(TZ)
  today = now.date()
  days_to_fetch = [("yesterday", today - timedelta(days=1))]

  weekday_names = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
  for i in range(7):
    target_date = today + timedelta(days=i)
    day_slug = weekday_names[target_date.weekday()]
    days_to_fetch.append((day_slug, target_date))

  return days_to_fetch


def parse_show_time(date_obj, time_str):
    parsed_time = datetime.strptime(time_str.strip(),  "%I:%M %p").time()
    return datetime.combine(date_obj, parsed_time, tzinfo=TZ)


def format_xmltv_time(dt):
    return dt.strftime("%Y%m%d%H%M%S %z")


def fetch_show_details(show_id, program_id, cache):
    if show_id in cache:
        return cache[show_id]

    try:
        res = requests.get(
            f"{BASE_URL}/api/airings/{show_id}", headers=HEADERS, timeout=10
        )
        if res.status_code == 200:
            details = res.json()

            program = details.get("program") or {}
            genre = details.get("genre") or {}
            sub_genre = details.get("subGenre") or {}

            categories = []
            if isinstance(genre, dict) and genre.get("name"):
                categories.append(str(genre["name"]))
            if isinstance(sub_genre, dict) and sub_genre.get("name"):
                categories.append(str(sub_genre["name"]))

            desc = (
                details.get("synopsis")
                or program.get("longSynopsis")
                or program.get("mediumSynopsis")
                or program.get("shortSynopsis")
            )

            parsed = {
                "desc": str(desc) if desc else "",
                "sub_title": (
                    str(details["episodeTitle"])
                    if details.get("episodeTitle")
                    else ""
                ),
                "categories": categories,
                "rating": (
                    str(details["classification"])
                    if details.get("classification")
                    else ""
                ),
                "icon": str(program["image"]) if program.get("image") else "",
            }
            cache[program_id] = parsed
            time.sleep(0.2)
            return parsed
    except requests.RequestException:
        pass

    return {}


def build_xmltv(region="71", fetch_details=True, output_file="guide.xml"):
    channels = {}
    raw_programmes = {}
    details_cache = {}

    for day_slug, cal_date in get_day_dates():
        params = {
            "day": day_slug,
            "timezone": "Australia/Sydney",
            "format": "json",
            "region": region
        }

        res = requests.get(f"{BASE_URL}/api/guide/", params=params, headers=HEADERS)
        if res.status_code != 200:
            continue

        for category in res.json():
            for channel in category.get("channels") or []:
                if channel.get("adPlacement") or channel.get("stickyRow"):
                    continue

            raw_id = channel.get("id")
            if not raw_id:
              continue
            ch_id = str(raw_id)

            if ch_id not in channels:
              logo = channel.get("logo")
              channels[ch_id] = {
                  "id": f"{channel.get('number')}-{ch_id}yourtv.com.au",
                  "display_name": channel.get("name"),
                  "lcn": str(channel.get("number", "")),
                  "icon": (
                      f"{BASE_URL}{logo}"
                      if logo and logo.startswith("/")
                      else logo
                  ),
              }
              raw_programmes[ch_id] = []


            last_dt = None
            for block in channel.get("blocks") or []:
              for show in block.get("shows") or []:
                time_str = show.get("date")
                if not time_str:
                  continue

                start_dt = parse_show_time(cal_date, time_str)
                if last_dt and start_dt < last_dt:
                  start_dt += timedelta(days=1)
                last_dt = start_dt

                raw_programmes[ch_id].append({
                    "show_id": show.get("id"),
                    "program_id": show.get("programId"),
                    "title": show.get("title"),
                    "start_dt": start_dt,
                })

        time.sleep(0.5)


    root = ET.Element("tv", {"generator-info-name": "CustomYourTVScraper"})

    for channel in channels.values():
        ch_element = ET.SubElement(root, "channel", id=str(channel["id"]))
        ET.SubElement(ch_element, "display-name").text = channel["display_name"]
        if channel["lcn"]:
            ET.SubElement(ch_element, "lcn").text = str(channel["lcn"])
        if channel["icon"]:
            ET.SubElement(ch_element, "icon", src=channel["icon"])

    for ch_id, shows in raw_programmes.items():
        shows.sort(key=lambda x: x["start_dt"])
        xml_ch_id = channels[ch_id]["id"]

        for i, show in enumerate(shows):
            start_dt = show["start_dt"]
            if i + 1 < len(shows) and (shows[i + 1]["start_dt"] - start_dt) <= timedelta(hours=6):
                stop_dt = shows[i + 1]["start_dt"]
            else:
                stop_dt = start_dt + timedelta(minutes=60)

            if stop_dt <= start_dt:
                continue

            prog_el = ET.SubElement(
                root,
                "programme",
                {
                    "start": format_xmltv_time(start_dt),
                    "stop": format_xmltv_time(stop_dt),
                    "channel": xml_ch_id,
                },
            )
            ET.SubElement(prog_el, "title").text = show["title"]

            if fetch_details and show["show_id"]:
                meta = fetch_show_details(
                      show["show_id"], show["program_id"], details_cache
                  )
                if meta.get("sub_title"):
                    ET.SubElement(prog_el, "sub-title").text = meta["sub_title"]
                if meta.get("desc"):
                    ET.SubElement(prog_el, "desc").text = meta["desc"]
                for cat in meta.get("categories", []):
                    ET.SubElement(prog_el, "category").text = cat
                if meta.get("icon"):
                    ET.SubElement(prog_el, "icon", {"src": meta["icon"]})
                if meta.get("rating"):
                    rating_el = ET.SubElement(prog_el, "rating")
                    ET.SubElement(rating_el, "value").text = meta["rating"]


    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ", level=0)
    tree.write(output_file, encoding="utf-8", xml_declaration=True)
    print(f"Saved {output_file} successfully!")


if __name__ == '__main__':
    build_xmltv(region="71", fetch_details=True)