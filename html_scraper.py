from bs4 import BeautifulSoup
import requests
import xml.etree.ElementTree as ET

def scrape() -> list:
    
    url = 'https://www.yourtv.com.au/api/guide/'
    days = ["yesterday", "mon", "tue", "wed", "thu", "fri", "sat", "sun"]
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/155.0.0.0 Safari/537.36 OPR/139.0.0.0"}


    response = requests.get(url, headers=headers)
    soup = BeautifulSoup(response.text, 'html.parser')

    channel_data, prog_data = [], []
    guide_data = [channel_data, prog_data]
    
    for row in soup.select("div.guide__row:not(.--sticky):not([data-channel-ad='true'])"):
        raw_id = row.get("data-channel-id")
        channel_name = row.get("data-channel-name")

        if not channel_name:
            continue

        channel_data.append({
            "id": f"{raw_id}.auepg.com.au",
            "display_name": channel_name,
            "lcn": row.get("data-channel-number"),
            "icon": row.get("data-channel-logo"),
        })

    return guide_data


def build_xml(guide_data: list) -> str:
    root = ET.Element("tv", {"generator-info-name": "CustomEPGScraper"})

    for item in guide_data:
        channel = ET.SubElement(root, "channel", id=item["id"])

        display_name = ET.SubElement(channel, "display-name")
        display_name.text = item["display_name"]

        if item["lcn"]:
            lcn = ET.SubElement(channel, "lcn")
            lcn.text = str(item["lcn"])

        if item["icon"]:
            ET.SubElement(channel, "icon", src=item["icon"])

    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="unicode")