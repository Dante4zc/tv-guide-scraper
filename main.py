import requests
from bs4 import BeautifulSoup


def scrape() -> list:
    
    url = 'https://www.yourtv.com.au/guide/wollongong/'
    headers = {"User-Agent": "Mozilla/5.0"}


    response = requests.get(url, headers)
    soup = BeautifulSoup(response.text, 'html.parser')

    guide_data = []

    for row in soup.select("div.guide__row:not([data-channel-ad='true'])"):
        channel_name = row.get("data-channel-name")
        channel_num = row.get("data-channel-number")

        if not channel_name:
            continue

        shows = []
        for block in row.select("div.guide__row__block"):
            link = block.select_one("a.show-link")
            if not link:
                continue
        
        title = link.select_one("h4").get_text(strip=True)
        airtime = link.select_one("p").get_text(strip=True)
        show_url = link.get("href")

        is_yesterday = "guide__row__block--yesterday" in block.get("class", [])

        shows.append({
            "title": title,
            "time": airtime,
            "url": f"https://yourtv.com.au{show_url}",
            "is_yesterday": is_yesterday,
        })

        guide_data.append(
            {"channel": channel_name, "number": channel_num, "shows": shows}
        )

    return guide_data

def display(guide_data: list):
    for ch in guide_data[:2]:
        print(f"\n=== {ch['channel']} (Ch {ch['number']}) ===")
        for s in ch["shows"][:5]:
            prefix = "[Yesterday] " if s["is_yesterday"] else ""
            print(f"  {prefix}{s['time']} - {s['title']}")
    


if __name__ == '__main__':
    display(scrape())
    