#!/usr/bin/env python3
"""Build xiish_lib/data/sites.json: {host: display name}.

Sources:
  1. Wikidata (CC0) — entities with an official-website (P856) statement,
     non-deprecated rank, English label -> real display name.
     Paginated via LIMIT/OFFSET over the statement index.
  2. Curated OVERRIDES (below) — brand-correct display names for the most
     common traffic and local network hosts; these win over Wikidata.

Run:  python3 tools/gen_site_data.py [max_rows]
Writes: xiish_lib/data/sites.json  (compact JSON)
"""
import json
import os
import re
import socket
import sys
import time
import urllib.parse
import urllib.request
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "xiish_lib", "data", "sites.json")
META = os.path.join(HERE, "..", "xiish_lib", "data", "sites-meta.json")
ENDPOINT = "https://query.wikidata.org/sparql"
PAGE = 50000
MAX_ROWS = int(sys.argv[1]) if len(sys.argv) > 1 else 300000

BASE = (
    "PREFIX wd: <http://www.wikidata.org/entity/> "
    "PREFIX wdt: <http://www.wikidata.org/prop/direct/> "
    "PREFIX wikibase: <http://wikiba.se/ontology#> "
    "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> "
)
QUERY = BASE + (
    "SELECT ?org ?name ?site WHERE { "
    "?org p:P856 ?st . ?st ps:P856 ?site . ?st wikibase:rank ?r . "
    "FILTER(?r != wikibase:DeprecatedRank) "
    "?org rdfs:label ?name . FILTER(LANG(?name) = \"en\") "
    "} LIMIT %d OFFSET %d"
)

LEGAL = re.compile(
    r"^\s*[,.]?\s*(?:the\s+)?(?:"
    r"llc|ltd|limited|inc|incorporat(?:ed|ion)|corp|corporation|co|company|"
    r"plc|gmbh|ag|kg|sa|sas|s\.a\.|s\.r\.l\.|srl|spa|s\.p\.a\.|bv|b\.v\.|nv|n\.v\.|"
    r"ou|oü|ab|oy|kft|doo|ooo|ao|pjsc|pt|pte|pty|lp|l\.p\.|llp|pllc|"
    r"sdn\.?bhd|berhad|holding|holdings|group|trust|partners|bank|university|"
    r"foundation|association|society|organization|corporation|laboratories|"
    r"technologies|technology|systems|software|studios|entertainment|"
    r"networks|media|communications|telecom|telecommunications|services|"
    r"global|international|worldwide|america|americas|europe|european|"
    r"republic|kingdom|federal|national|state|public|official|"
    r"^[a-z]{1,2}\s*(?:llc|inc|ltd|co|gmbh|ag|sa|sas|srl|bv|nv|plc)"
    r")\s*[,.]?\s*$",
    re.I,
)
_TRIM = re.compile(r"\s{2,}|\s+\.\s*$|\.\s*$")


def _name_clean(name):
    n = name.strip()
    n = n.replace("  ", " ")
    changed = True
    while changed and len(n) > 1:
        changed = False
        m = LEGAL.match(n)
        if m:
            n = n[: m.start()].strip()
            n = re.sub(r"[,.;\s]+$", "", n)
            changed = bool(n)
    n = re.sub(r"^[,.;\s]+|[,.;\s]+$", "", n)
    if len(n) < 2:
        return ""
    return n


def _host_clean(site):
    site = site.strip()
    if "://" not in site:
        site = "http://" + site
    try:
        host = urlparse(site).netloc
    except ValueError:
        return ""
    if not host:
        return ""
    host = host.lower()
    host = re.sub(r"^www\.", "", host)
    if host.startswith("www."):
        host = host[4:]
    host = host.split(":", 1)[0]
    if not host or "." not in host:
        return ""
    if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", host):
        return ""
    if re.search(r"[^a-z0-9.\-\u00a1-\uffff]", host):
        return ""
    return host.strip(".")


OVERRIDES = {
    "google.com": "Google", "youtube.com": "YouTube", "youtu.be": "YouTube",
    "gmail.com": "Gmail", "googlemail.com": "Gmail", "drive.google.com": "Google Drive",
    "photos.google.com": "Google Photos", "maps.google.com": "Google Maps",
    "play.google.com": "Google Play", "translate.google.com": "Google Translate",
    "meet.google.com": "Google Meet", "docs.google.com": "Google Docs",
    "calendar.google.com": "Google Calendar", "mail.google.com": "Gmail",
    "accounts.google.com": "Google Account", "myaccount.google.com": "Google Account",
    "one.google.com": "Google One", "keep.google.com": "Google Keep",
    "classroom.google.com": "Google Classroom", "news.google.com": "Google News",
    "chat.google.com": "Google Chat", "sites.google.com": "Google Sites",
    "console.cloud.google.com": "Google Cloud Console", "cloud.google.com": "Google Cloud",
    "firebase.google.com": "Firebase", "cloud.google.com": "Google Cloud",
    "googleusercontent.com": "Google", "gstatic.com": "Google", "ggpht.com": "Google",
    "googleapis.com": "Google API", "googlevideo.com": "YouTube",
    "google-analytics.com": "Google Analytics", "googletagmanager.com": "Google Tag Manager",
    "doubleclick.net": "Google Ads", "googleadservices.com": "Google Ads",
    "googlesyndication.com": "Google Ads", "googletagservices.com": "Google Ads",
    "android.com": "Android", "google.com.co": "Google Colombia",
    "google.co.uk": "Google UK", "google.co.in": "Google India",
    "google.de": "Google Germany", "google.fr": "Google France",
    "google.es": "Google Spain", "google.it": "Google Italy",
    "google.co.jp": "Google Japan", "google.com.br": "Google Brazil",
    "google.com.mx": "Google Mexico", "google.ca": "Google Canada",
    "google.com.au": "Google Australia", "google.ru": "Google Russia",
    "google.co.id": "Google Indonesia", "google.com.tr": "Google Turkey",
    "google.co.th": "Google Thailand", "google.com.tw": "Google Taiwan",
    "google.com.pk": "Google Pakistan", "google.com.eg": "Google Egypt",
    "google.co.za": "Google South Africa", "google.co.kr": "Google Korea",
    "google.com.ua": "Google Ukraine", "google.com.ar": "Google Argentina",
    "google.com.pe": "Google Peru", "google.com.co": "Google Colombia",
    "google.co.ve": "Google Venezuela", "google.cl": "Google Chile",
    "google.nl": "Google Netherlands", "google.be": "Google Belgium",
    "google.se": "Google Sweden", "google.pl": "Google Poland",
    "google.pt": "Google Portugal", "google.cz": "Google Czechia",
    "google.at": "Google Austria", "google.ch": "Google Switzerland",
    "google.ie": "Google Ireland", "google.nz": "Google New Zealand",
    "google.gr": "Google Greece", "google.hu": "Google Hungary",
    "google.dk": "Google Denmark", "google.fi": "Google Finland",
    "google.no": "Google Norway", "google.co.il": "Google Israel",
    "google.co.za": "Google South Africa", "google.com.ng": "Google Nigeria",
    "google.com.vn": "Google Vietnam", "google.com.my": "Google Malaysia",
    "google.com.ph": "Google Philippines", "google.com.sg": "Google Singapore",
    "google.com.hk": "Google Hong Kong", "google.co.nz": "Google New Zealand",
    "facebook.com": "Facebook", "fb.com": "Facebook", "fb.me": "Facebook",
    "fbcdn.net": "Facebook", "facebook.net": "Facebook", "messenger.com": "Messenger",
    "m.me": "Messenger", "instagram.com": "Instagram", "cdninstagram.com": "Instagram",
    "whatsapp.com": "WhatsApp", "whatsapp.net": "WhatsApp", "meta.com": "Meta",
    "x.com": "X (Twitter)", "twitter.com": "X (Twitter)", "t.co": "X (Twitter)",
    "twimg.com": "X (Twitter)", "tiktok.com": "TikTok", "tiktokcdn.com": "TikTok",
    "tiktokv.com": "TikTok", "douyin.com": "Douyin", "bytedance.com": "ByteDance",
    "reddit.com": "Reddit", "redd.it": "Reddit", "discord.com": "Discord",
    "discord.gg": "Discord", "discordapp.com": "Discord", "telegram.org": "Telegram",
    "t.me": "Telegram", "telegram.me": "Telegram", "signal.org": "Signal",
    "wechat.com": "WeChat", "qq.com": "QQ", "weibo.com": "Weibo",
    "vk.com": "VK", "ok.ru": "Odnoklassniki", "yandex.com": "Yandex",
    "yandex.ru": "Yandex", "yandex.net": "Yandex", "yastatic.net": "Yandex",
    "baidu.com": "Baidu", "alibaba.com": "Alibaba", "taobao.com": "Taobao",
    "tmall.com": "Tmall", "aliexpress.com": "AliExpress", "alipay.com": "Alipay",
    "aliyun.com": "Alibaba Cloud", "aliyuncs.com": "Alibaba Cloud",
    "alicdn.com": "Alibaba CDN", "pinterest.com": "Pinterest", "pinimg.com": "Pinterest",
    "snapchat.com": "Snapchat", "tumblr.com": "Tumblr", "linkedin.com": "LinkedIn",
    "lynda.com": "LinkedIn Learning", "skype.com": "Skype", "github.com": "GitHub",
    "githubusercontent.com": "GitHub", "gitlab.com": "GitLab", "bitbucket.org": "Bitbucket",
    "microsoft.com": "Microsoft", "microsoftonline.com": "Microsoft 365",
    "live.com": "Outlook", "outlook.com": "Outlook", "office.com": "Office 365",
    "office365.com": "Office 365", "sharepoint.com": "SharePoint",
    "onedrive.com": "OneDrive", "bing.com": "Bing", "msn.com": "MSN",
    "xbox.com": "Xbox", "xboxlive.com": "Xbox Live", "windows.com": "Windows",
    "windowsupdate.com": "Windows Update", "msecnd.net": "Microsoft",
    "msftconnecttest.com": "Microsoft (network check)", "aka.ms": "Microsoft",
    "microsoftupdate.com": "Windows Update", "azure.com": "Microsoft Azure",
    "visualstudio.com": "Visual Studio", "stackoverflow.com": "Stack Overflow",
    "stackexchange.com": "Stack Exchange", "amazon.com": "Amazon",
    "amazon.co.uk": "Amazon UK", "amazon.de": "Amazon Germany",
    "amazon.co.jp": "Amazon Japan", "amazon.in": "Amazon India",
    "amazon.ca": "Amazon Canada", "amazon.com.br": "Amazon Brazil",
    "amazon.com.mx": "Amazon Mexico", "amazon.es": "Amazon Spain",
    "amazon.it": "Amazon Italy", "amazon.fr": "Amazon France",
    "amazonaws.com": "AWS", "cloudfront.net": "AWS CloudFront",
    "twitch.tv": "Twitch", "primevideo.com": "Amazon Prime Video",
    "imdb.com": "IMDb", "audible.com": "Audible", "amazonpay.com": "Amazon Pay",
    "apple.com": "Apple", "icloud.com": "iCloud", "me.com": "Apple",
    "mac.com": "Apple", "itunes.com": "iTunes", "appstore.com": "App Store",
    "mzstatic.com": "Apple", "apple-cloudkit.com": "iCloud",
    "apple-dns.net": "Apple", "captive.apple.com": "Apple (network check)",
    "push.apple.com": "Apple Push", "gs.apple.com": "Apple",
    "netflix.com": "Netflix", "netflix.net": "Netflix", "nflxvideo.net": "Netflix",
    "nflximg.net": "Netflix", "nflxso.net": "Netflix", "nflxext.com": "Netflix",
    "spotify.com": "Spotify", "spotifycdn.com": "Spotify", "scdn.co": "Spotify",
    "hulu.com": "Hulu", "hbomax.com": "HBO Max", "max.com": "Max (HBO)",
    "discoveryplus.com": "Discovery+", "disneyplus.com": "Disney+",
    "disney.com": "Disney", "paramountplus.com": "Paramount+",
    "paramount.com": "Paramount", "peacocktv.com": "Peacock",
    "nbc.com": "NBC", "crunchyroll.com": "Crunchyroll", "plex.tv": "Plex",
    "roku.com": "Roku", "tubitv.com": "Tubi", "pluto.tv": "Pluto TV",
    "dailymotion.com": "Dailymotion", "vimeo.com": "Vimeo", "vudu.com": "Vudu",
    "pandora.com": "Pandora", "deezer.com": "Deezer", "soundcloud.com": "SoundCloud",
    "zoom.us": "Zoom", "zoom.com": "Zoom", "webex.com": "Webex",
    "gotomeeting.com": "GoToMeeting", "slack.com": "Slack", "slack-edge.com": "Slack",
    "dropbox.com": "Dropbox", "dropboxstatic.com": "Dropbox",
    "dropboxusercontent.com": "Dropbox", "notion.so": "Notion", "notion.site": "Notion",
    "trello.com": "Trello", "asana.com": "Asana", "atlassian.com": "Atlassian",
    "jira.com": "Jira", "confluence.com": "Confluence", "evernote.com": "Evernote",
    "uber.com": "Uber", "ubereats.com": "Uber Eats", "lyft.com": "Lyft",
    "bolt.eu": "Bolt", "doordash.com": "DoorDash", "grubhub.com": "Grubhub",
    "instacart.com": "Instacart", "postmates.com": "Postmates",
    "airbnb.com": "Airbnb", "booking.com": "Booking.com", "expedia.com": "Expedia",
    "tripadvisor.com": "Tripadvisor", "kayak.com": "Kayak",
    "skyscanner.net": "Skyscanner", "waze.com": "Waze", "nest.com": "Google Nest",
    "fitbit.com": "Fitbit", "garmin.com": "Garmin", "paypal.com": "PayPal",
    "paypalobjects.com": "PayPal", "stripe.com": "Stripe", "squareup.com": "Square",
    "venmo.com": "Venmo", "cash.app": "Cash App", "cashapp.com": "Cash App",
    "zellepay.com": "Zelle", "wise.com": "Wise", "revolut.com": "Revolut",
    "monzo.com": "Monzo", "n26.com": "N26", "klarna.com": "Klarna",
    "affirm.com": "Affirm", "afterpay.com": "Afterpay", "shopify.com": "Shopify",
    "shopifyapps.com": "Shopify", "coinbase.com": "Coinbase",
    "coingecko.com": "CoinGecko", "coinmarketcap.com": "CoinMarketCap",
    "binance.com": "Binance", "binance.us": "Binance US", "kraken.com": "Kraken",
    "gemini.com": "Gemini", "bitfinex.com": "Bitfinex", "bybit.com": "Bybit",
    "okx.com": "OKX", "bitstamp.com": "Bitstamp", "metamask.io": "MetaMask",
    "ledger.com": "Ledger", "blockchain.info": "Blockchain.com",
    "etherscan.io": "Etherscan", "solscan.io": "Solscan",
    "chase.com": "Chase", "bankofamerica.com": "Bank of America",
    "wellsfargo.com": "Wells Fargo", "citibank.com": "Citi", "capitalone.com": "Capital One",
    "usbank.com": "U.S. Bank", "pnc.com": "PNC", "td.com": "TD Bank",
    "tdbank.com": "TD Bank", "discover.com": "Discover", "americanexpress.com": "Amex",
    "barclays.co.uk": "Barclays", "hsbc.com": "HSBC", "hsbc.co.uk": "HSBC UK",
    "lloydsbank.co.uk": "Lloyds Bank", "natwest.com": "NatWest",
    "santander.com": "Santander", "bbva.com": "BBVA", "ing.com": "ING",
    "deutsche-bank.de": "Deutsche Bank", "bnpparibas.com": "BNP Paribas",
    "rbc.com": "RBC", "scotiabank.com": "Scotiabank", "bmo.com": "BMO",
    "cibc.com": "CIBC", "commonwealthbank.com.au": "Commonwealth Bank",
    "westpac.com.au": "Westpac", "anz.com.au": "ANZ", "nab.com.au": "NAB",
    "itau.com.br": "Itaú", "mercadopago.com": "Mercado Pago",
    "mercadolibre.com": "Mercado Libre", "walmart.com": "Walmart",
    "target.com": "Target", "costco.com": "Costco", "bestbuy.com": "Best Buy",
    "ikea.com": "IKEA", "homedepot.com": "Home Depot", "lowes.com": "Lowe's",
    "ebay.com": "eBay", "ebayimg.com": "eBay", "etsy.com": "Etsy",
    "shein.com": "SHEIN", "temu.com": "Temu", "wish.com": "Wish",
    "flipkart.com": "Flipkart", "myntra.com": "Myntra", "zalando.com": "Zalando",
    "asos.com": "ASOS", "hm.com": "H&M", "nike.com": "Nike", "adidas.com": "adidas",
    "samsung.com": "Samsung", "samsungcloud.com": "Samsung Cloud",
    "smartthings.com": "Samsung SmartThings", "samsungotn.net": "Samsung TV",
    "secb2b.com": "Samsung", "samsungtvplus.com": "Samsung TV Plus",
    "xiaomi.com": "Xiaomi", "mi.com": "Xiaomi", "miui.com": "Xiaomi MIUI",
    "xiaomiyun.com": "Xiaomi", "oppo.com": "OPPO", "vivo.com": "vivo",
    "oneplus.com": "OnePlus", "huawei.com": "Huawei", "honor.com": "HONOR",
    "realme.com": "realme", "zte.com": "ZTE", "motorola.com": "Motorola",
    "lg.com": "LG", "sony.com": "Sony", "sonymobile.com": "Sony Mobile",
    "nokia.com": "Nokia", "nokia.net": "Nokia", "ericsson.com": "Ericsson",
    "qualcomm.com": "Qualcomm", "broadcom.com": "Broadcom", "mediatek.com": "MediaTek",
    "verizon.com": "Verizon", "vzw.com": "Verizon", "att.com": "AT&T",
    "att.net": "AT&T", "t-mobile.com": "T-Mobile US", "t-mobile.net": "T-Mobile",
    "cricketwireless.com": "Cricket Wireless", "metropcs.com": "Metro by T-Mobile",
    "visible.com": "Visible", "boostmobile.com": "Boost Mobile",
    "uscellular.com": "UScellular", "straighttalk.com": "Straight Talk",
    "xfinity.com": "Xfinity", "comcast.net": "Comcast", "comcast.com": "Comcast",
    "spectrum.com": "Spectrum", "spectrum.net": "Spectrum", "cox.net": "Cox",
    "centurylink.com": "CenturyLink", "frontier.com": "Frontier",
    "optimum.com": "Optimum", "verizon.net": "Verizon", "bell.ca": "Bell",
    "rogers.com": "Rogers", "fido.ca": "Fido", "telus.com": "Telus",
    "koodomobile.com": "Koodo", "shaw.ca": "Shaw", "videotron.ca": "Vidéotron",
    "vodafone.com": "Vodafone", "vodafone.co.uk": "Vodafone UK",
    "vodafone.it": "Vodafone Italy", "vodafone.de": "Vodafone Germany",
    "o2.co.uk": "O2", "ee.co.uk": "EE", "three.co.uk": "Three",
    "giffgaff.com": "giffgaff", "t-mobile.de": "T-Mobile Germany",
    "telefonica.com": "Telefónica", "movistar.es": "Movistar", "orange.com": "Orange",
    "orange.fr": "Orange France", "sfr.fr": "SFR", "free.fr": "Free",
    "bouyguestelecom.fr": "Bouygues Telecom", "tele2.com": "Tele2",
    "telenor.com": "Telenor", "telia.com": "Telia", "t-online.de": "T-Online",
    "telekom.de": "Telekom", "deutsche-telekom.com": "Deutsche Telekom",
    "swisscom.ch": "Swisscom", "sunrise.ch": "Sunrise", "a1.net": "A1 Telekom",
    "kpn.com": "KPN", "ziggo.nl": "Ziggo", "telenet.be": "Telenet",
    "proximus.be": "Proximus", "iliad.it": "Iliad", "tim.it": "TIM",
    "mtn.com": "MTN", "airtel.com": "Airtel", "airtel.in": "Airtel India",
    "jio.com": "Jio", "nttdocomo.co.jp": "NTT Docomo", "kddi.com": "KDDI",
    "softbank.jp": "SoftBank", "kt.com": "KT", "sktelecom.com": "SK Telecom",
    "singtel.com": "Singtel", "starhub.com": "StarHub", "telstra.com.au": "Telstra",
    "optus.com.au": "Optus", "spark.co.nz": "Spark", "tp-link.com": "TP-Link",
    "tplinkcloud.com": "TP-Link Cloud", "tplinkwifi.net": "TP-Link Router Admin",
    "tplogin.cn": "TP-Link Router Admin", "mywifiext.net": "Netgear Extender",
    "routerlogin.com": "Netgear Router", "routerlogin.net": "Netgear Router",
    "asusrouter.com": "ASUS Router", "ui.com": "Ubiquiti", "ubnt.com": "Ubiquiti",
    "mikrotik.com": "MikroTik", "openwrt.org": "OpenWrt", "synology.com": "Synology",
    "quickconnect.to": "Synology", "myqnapcloud.com": "QNAP Cloud",
    "qnap.com": "QNAP", "dlink.com": "D-Link", "belkin.com": "Belkin",
    "mycloud.com": "WD My Cloud", "fritz.box": "Fritz!Box Router",
    "netgear.com": "Netgear", "zyxel.com": "Zyxel", "tenda.com.cn": "Tenda",
    "cloudflare.com": "Cloudflare", "cloudflareinsights.com": "Cloudflare",
    "cloudflare-dns.com": "Cloudflare", "akamai.com": "Akamai",
    "akamaihd.net": "Akamai", "akamaized.net": "Akamai", "fastly.com": "Fastly",
    "fastly.net": "Fastly", "jsdelivr.net": "jsDelivr", "unpkg.com": "unpkg",
    "cdnjs.com": "cdnjs", "bootstrapcdn.com": "Bootstrap CDN",
    "netlify.com": "Netlify", "vercel.com": "Vercel", "herokuapp.com": "Heroku",
    "digitalocean.com": "DigitalOcean", "linode.com": "Linode", "vultr.com": "Vultr",
    "hetzner.com": "Hetzner", "ovh.com": "OVH", "contabo.com": "Contabo",
    "scaleway.com": "Scaleway", "oraclecloud.com": "Oracle Cloud", "ibm.com": "IBM",
    "redhat.com": "Red Hat", "letsencrypt.org": "Let's Encrypt", "digicert.com": "DigiCert",
    "globalsign.com": "GlobalSign", "entrust.com": "Entrust", "comodo.com": "Comodo",
    "sectigo.com": "Sectigo", "godaddy.com": "GoDaddy", "namecheap.com": "Namecheap",
    "networksolutions.com": "Network Solutions", "porkbun.com": "Porkbun",
    "hover.com": "Hover", "name.com": "Name.com", "opendns.com": "OpenDNS",
    "nextdns.io": "NextDNS", "quad9.net": "Quad9", "adguard.com": "AdGuard",
    "virustotal.com": "VirusTotal", "shodan.io": "Shodan", "censys.io": "Censys",
    "greynoise.io": "GreyNoise", "urlscan.io": "urlscan.io",
    "abuseipdb.com": "AbuseIPDB", "haveibeenpwned.com": "Have I Been Pwned",
    "crt.sh": "crt.sh", "bgp.he.net": "Hurricane Electric", "ipinfo.io": "IPinfo",
    "whatismyipaddress.com": "WhatIsMyIP", "ipleak.net": "IPLeak",
    "ip-api.com": "ip-api", "maxmind.com": "MaxMind", "mitre.org": "MITRE",
    "owasp.org": "OWASP", "nist.gov": "NIST", "cisa.gov": "CISA",
    "github.io": "GitHub Pages", "vercel.app": "Vercel", "onrender.com": "Render",
    "render.com": "Render", "fly.dev": "Fly.io", "deno.dev": "Deno Deploy",
    "google.com/url": "Google", "scorecardresearch.com": "Comscore",
    "comscore.com": "Comscore", "adobedtm.com": "Adobe", "omtrdc.net": "Adobe",
    "hotjar.com": "Hotjar", "mixpanel.com": "Mixpanel", "amplitude.com": "Amplitude",
    "segment.com": "Segment", "fullstory.com": "FullStory", "newrelic.com": "New Relic",
    "datadoghq.com": "Datadog", "sentry.io": "Sentry", "bugsnag.com": "Bugsnag",
    "appsflyer.com": "AppsFlyer", "adjust.com": "Adjust", "branch.io": "Branch",
    "onesignal.com": "OneSignal", "crashlytics.com": "Crashlytics",
    "facebookcorewwwi.onion": "Facebook", "weather.com": "The Weather Channel",
    "accuweather.com": "AccuWeather", "openweathermap.org": "OpenWeatherMap",
    "wunderground.com": "Weather Underground", "wikipedia.org": "Wikipedia",
    "wikimedia.org": "Wikimedia", "wiktionary.org": "Wiktionary",
    "news.ycombinator.com": "Hacker News", "ycombinator.com": "Y Combinator",
    "medium.com": "Medium", "substack.com": "Substack", "blogger.com": "Blogger",
    "blogspot.com": "Blogger", "wordpress.com": "WordPress.com",
    "wordpress.org": "WordPress", "wix.com": "Wix", "squarespace.com": "Squarespace",
    "weebly.com": "Weebly", "ghost.org": "Ghost", "cnn.com": "CNN",
    "bbc.co.uk": "BBC", "bbc.com": "BBC", "nytimes.com": "The New York Times",
    "wsj.com": "The Wall Street Journal", "theguardian.com": "The Guardian",
    "reuters.com": "Reuters", "bloomberg.com": "Bloomberg", "cnet.com": "CNET",
    "theverge.com": "The Verge", "arstechnica.com": "Ars Technica",
    "yahoo.com": "Yahoo", "yahoo.co.jp": "Yahoo Japan", "aol.com": "AOL",
    "protonmail.com": "Proton Mail", "proton.me": "Proton", "tutanota.com": "Tuta",
    "gmx.com": "GMX", "mail.com": "mail.com", "zoho.com": "Zoho",
    "steampowered.com": "Steam", "steamcommunity.com": "Steam Community",
    "steamstatic.com": "Steam", "steamcontent.com": "Steam",
    "epicgames.com": "Epic Games", "unrealengine.com": "Unreal Engine",
    "origin.com": "EA Origin", "ea.com": "Electronic Arts", "playstation.com": "PlayStation",
    "nintendo.com": "Nintendo", "roblox.com": "Roblox", "rbxcdn.com": "Roblox",
    "minecraft.net": "Minecraft", "mojang.com": "Mojang", "riotgames.com": "Riot Games",
    "leagueoflegends.com": "League of Legends", "tencent.com": "Tencent",
    "gog.com": "GOG", "humblebundle.com": "Humble Bundle", "itch.io": "itch.io",
    "unity.com": "Unity", "unity3d.com": "Unity", "garena.com": "Garena",
    "steamdb.info": "SteamDB", "steamcharts.com": "Steam Charts",
    "duolingo.com": "Duolingo", "quizlet.com": "Quizlet", "khanacademy.org": "Khan Academy",
    "coursera.org": "Coursera", "edx.org": "edX", "udemy.com": "Udemy",
    "codecademy.com": "Codecademy", "leetcode.com": "LeetCode",
    "geeksforgeeks.org": "GeeksforGeeks", "w3schools.com": "W3Schools",
    "canvaslms.com": "Canvas LMS", "blackboard.com": "Blackboard",
    "schoology.com": "Schoology", "openstreetmap.org": "OpenStreetMap",
    "mapbox.com": "Mapbox", "here.com": "HERE Maps", "tplink.com": "TP-Link",
    "meross.com": "Meross", "wyze.com": "Wyze", "ring.com": "Ring",
    "arlo.com": "Arlo", "eufylife.com": "Eufy", "meethue.com": "Philips Hue",
    "sonos.com": "Sonos", "bose.com": "Bose", "jbl.com": "JBL",
    "irobot.com": "iRobot", "withings.com": "Withings", "ecobee.com": "ecobee",
    "aqara.com": "Aqara", "tuya.com": "Tuya", "tuya-us.com": "Tuya",
    "kasa.com": "TP-Link Kasa", "alexa.amazon.com": "Alexa", "a2z.com": "Amazon",
    "garmin.com": "Garmin", "polar.com": "Polar", "coros.com": "COROS",
    "strava.com": "Strava", "mapmyrun.com": "MapMyRun", "nike.com": "Nike",
    "airtag.apple.com": "Apple", "google.com.hk": "Google Hong Kong",
    "mail.ru": "Mail.ru", "rambler.ru": "Rambler", "pikabu.ru": "Pikabu",
    "habr.com": "Habr", "livejournal.com": "LiveJournal", "avito.ru": "Avito",
    "ozon.ru": "Ozon", "wildberries.ru": "Wildberries", "sberbank.ru": "Sberbank",
    "vtb.ru": "VTB", "tinkoff.ru": "Tinkoff", "gosuslugi.ru": "Gosuslugi",
    "epicgames.com": "Epic Games", "fortnite.com": "Fortnite",
    "dota2.com": "Dota 2", "csgo.com": "Counter-Strike", "valorant.com": "Valorant",
    "apexlegends.com": "Apex Legends", "garena.com": "Garena",
    "mozilla.org": "Mozilla", "firefox.com": "Firefox", "mozilla.com": "Mozilla",
    "googlechrome.com": "Chrome", "chromium.org": "Chromium",
    "opera.com": "Opera", "brave.com": "Brave", "duckduckgo.com": "DuckDuckGo",
    "startpage.com": "Startpage", "ecosia.org": "Ecosia", "qwant.com": "Qwant",
    "torproject.org": "Tor Project", "eff.org": "EFF", "privacytools.io": "Privacy Guides",
    "nordvpn.com": "NordVPN", "expressvpn.com": "ExpressVPN",
    "surfshark.com": "Surfshark", "privateinternetaccess.com": "PIA",
    "mullvad.net": "Mullvad", "protonvpn.com": "Proton VPN", "windscribe.com": "Windscribe",
    "openvpn.com": "OpenVPN", "openvpn.net": "OpenVPN", "wireguard.com": "WireGuard",
    "tails.net": "Tails", "whonix.org": "Whonix", "kali.org": "Kali Linux",
    "kalilinux.com": "Kali Linux", "parrotsec.org": "Parrot OS",
    "android.com": "Android", "androidcentral.com": "Android Central",
    "xda-developers.com": "XDA Developers", "apkmirror.com": "APKMirror",
    "apkpure.com": "APKPure", "f-droid.org": "F-Droid", "termux.dev": "Termux",
    "isthe.com": "isthe", "smartnews.com": "SmartNews", "flipboard.com": "Flipboard",
    "feedly.com": "Feedly", "inoreader.com": "Inoreader", "rss.app": "RSS.app",
    "sparkmailapp.com": "Spark Mail", "thunderbird.net": "Thunderbird",
    "fastmail.com": "Fastmail", "hey.com": "HEY", "superhuman.com": "Superhuman",
    "canva.com": "Canva", "figma.com": "Figma", "adobe.com": "Adobe",
    "adobe.io": "Adobe", "photoshop.com": "Photoshop", "lightroom.adobe.com": "Adobe Lightroom",
    "dribbble.com": "Dribbble", "behance.net": "Behance", "flickr.com": "Flickr",
    "500px.com": "500px", "unsplash.com": "Unsplash", "pexels.com": "Pexels",
    "gettyimages.com": "Getty Images", "shutterstock.com": "Shutterstock",
    "envato.com": "Envato", "creativemarket.com": "Creative Market",
    "premiumize.me": "Premiumize", "real-debrid.com": "Real-Debrid",
    "archive.org": "Internet Archive", "archive.ph": "archive.today",
    "web.archive.org": "Wayback Machine", "web.archive.org": "Wayback Machine",
    "zlib.gl": "Z-Library", "annas-archive.org": "Anna's Archive",
    "libgen.rs": "Library Genesis", "libgen.is": "Library Genesis",
    "sci-hub.se": "Sci-Hub", "sci-hub.ru": "Sci-Hub", "x2download.com": "x2download",
    "keep2share.com": "Keep2Share", "nitroflare.com": "Nitroflare",
    "rapidgator.net": "Rapidgator", "uploadhaven.com": "UploadHaven",
    "mega.nz": "MEGA", "mega.io": "MEGA", "wetransfer.com": "WeTransfer",
    "mediafire.com": "MediaFire", "gofile.io": "GoFile", "zippyshare.com": "Zippyshare",
    "4shared.com": "4shared", "pixeldrain.com": "PixelDrain", "catbox.moe": "Catbox",
    "litterbox.catbox.moe": "Catbox", "mangadex.org": "MangaDex", "manganelo.com": "Manganelo",
    "bato.to": "Bato.to", "kissanime.com": "KissAnime", "9anime.to": "9anime",
    "anilist.co": "AniList", "myanimelist.net": "MyAnimeList", "animelist.co": "AniList",
    "hummingbird.me": "Hummingbird", "crunchyroll.com": "Crunchyroll",
    "hidive.com": "HIDIVE", "funi.to": "Funimation", "wakanim.tv": "Wakanim",
    "redditmedia.com": "Reddit", "redditstatic.com": "Reddit", "vscode.dev": "VS Code",
    "code.visualstudio.com": "VS Code", "replit.com": "Replit", "glitch.com": "Glitch",
    "codepen.io": "CodePen", "jsfiddle.net": "JSFiddle", "codesandbox.io": "CodeSandbox",
    "stackblitz.com": "StackBlitz", "npmjs.com": "npm", "pypi.org": "PyPI",
    "python.org": "Python", "nodejs.org": "Node.js", "deno.com": "Deno",
    "rust-lang.org": "Rust", "golang.org": "Go", "go.dev": "Go",
    "gcc.gnu.org": "GCC", "llvm.org": "LLVM", "kernel.org": "Linux Kernel",
    "linux.org": "Linux", "ubuntu.com": "Ubuntu", "debian.org": "Debian",
    "archlinux.org": "Arch Linux", "fedoraproject.org": "Fedora",
    "opensuse.org": "openSUSE", "gentoo.org": "Gentoo", "suse.com": "SUSE",
    "redhat.com": "Red Hat", "docker.com": "Docker", "kubernetes.io": "Kubernetes",
    "terraform.io": "Terraform", "ansible.com": "Ansible", "puppet.com": "Puppet",
    "chef.io": "Chef", "saltproject.io": "Salt", "hashicorp.com": "HashiCorp",
    "vagrantup.com": "Vagrant", "grafana.com": "Grafana", "prometheus.io": "Prometheus",
    "elastic.co": "Elastic", "kibana.com": "Kibana", "logstash.com": "Logstash",
    "sonarqube.com": "SonarQube", "jenkins.io": "Jenkins", "gitlab.io": "GitLab Pages",
    "travis-ci.com": "Travis CI", "circleci.com": "CircleCI",
    "githubactions.com": "GitHub Actions", "azuredevops.com": "Azure DevOps",
    "jetbrains.com": "JetBrains", "intellij.com": "IntelliJ", "pycharm.com": "PyCharm",
    "vscode.com": "VS Code", "sublimetext.com": "Sublime Text", "atom.io": "Atom",
    "notepad-plus-plus.org": "Notepad++", "vim.org": "Vim", "neovim.io": "Neovim",
    "emacs.org": "GNU Emacs", "zsh.org": "Zsh", "bash.org": "Bash",
    "gnu.org": "GNU", "fsf.org": "FSF", "apache.org": "Apache",
    "apache.com": "Apache", "nginx.org": "nginx", "nginx.com": "nginx",
    "apachefriends.org": "XAMPP", "mamp.info": "MAMP", "localhost": "Local host",
    "gimp.org": "GIMP", "inkscape.org": "Inkscape", "blender.org": "Blender",
    "krita.org": "Krita", "audacityteam.org": "Audacity", "vlc.org": "VLC",
    "videolan.org": "VideoLAN", "obsproject.com": "OBS Studio",
    "ffmpeg.org": "FFmpeg", "handbrake.fr": "HandBrake", "7-zip.org": "7-Zip",
    "winrar.com": "WinRAR", "filezilla-project.org": "FileZilla",
    "putty.org": "PuTTY", "bitvise.com": "Bitvise", "mobaxterm.com": "MobaXterm",
    "cygwin.com": "Cygwin", "msys2.org": "MSYS2", "gitforwindows.org": "Git for Windows",
    "wireshark.org": "Wireshark", "tcpdump.org": "tcpdump", "nmap.org": "Nmap",
    "metasploit.com": "Metasploit", "rapid7.com": "Rapid7", "burpsuite.com": "Burp Suite",
    "portswigger.net": "PortSwigger", "owasp.com": "OWASP", "sectools.org": "SecTools",
    "aircrack-ng.org": "Aircrack-ng", "hashcat.net": "Hashcat", "john.att": "John the Ripper",
    "openwall.com": "Openwall", "hydra.com": "THC-Hydra", "thc.org": "THC",
    "kali.org": "Kali Linux", "exiftool.org": "ExifTool", "steghide.com": "Steghide",
    "stegsolve.com": "Stegsolve", "volatilityfoundation.org": "Volatility",
    "fireeye.com": "FireEye", "mandiant.com": "Mandiant", "crowdstrike.com": "CrowdStrike",
    "sentinelone.com": "SentinelOne", "trendmicro.com": "Trend Micro",
    "symantec.com": "Symantec", "mcafee.com": "McAfee", "kaspersky.com": "Kaspersky",
    "eset.com": "ESET", "avast.com": "Avast", "avg.com": "AVG", "bitdefender.com": "Bitdefender",
    "malwarebytes.com": "Malwarebytes", "sophos.com": "Sophos", "checkpoint.com": "Check Point",
    "paloaltonetworks.com": "Palo Alto", "fortinet.com": "Fortinet",
    "cisco.com": "Cisco", "juniper.net": "Juniper", "arista.com": "Arista",
    "huawei.com": "Huawei", "nokia.com": "Nokia", "zte.com": "ZTE",
    "ericsson.com": "Ericsson", "quic.cloud": "QUIC.cloud", "bunny.net": "Bunny CDN",
    "bunnycdn.com": "Bunny CDN", "keycdn.com": "KeyCDN", "cdn77.com": "CDN77",
    "stackpath.com": "StackPath", "imperva.com": "Imperva", "incapsula.com": "Incapsula",
    "sucuri.net": "Sucuri", "siteground.com": "SiteGround", "bluehost.com": "Bluehost",
    "hostgator.com": "HostGator", "dreamhost.com": "DreamHost", "godaddy.com": "GoDaddy",
    "namecheap.com": "Namecheap", "123-reg.co.uk": "123-reg", "ionos.com": "IONOS",
    "1and1.com": "IONOS", "lunarpages.com": "LunarPages", "hostinger.com": "Hostinger",
    "a2hosting.com": "A2 Hosting", "inmotionhosting.com": "InMotion Hosting",
    "wpengine.com": "WP Engine", "kinsta.com": "Kinsta", "flywheel.com": "Flywheel",
    "pantheon.io": "Pantheon", "vercel.com": "Vercel", "netlify.com": "Netlify",
    "cloudflare.com": "Cloudflare", "pages.dev": "Cloudflare Pages",
    "workers.dev": "Cloudflare Workers", "cf-ipfs.com": "Cloudflare IPFS",
    "youtube-nocookie.com": "YouTube", "googleusercontent.com": "Google",
    "google.com": "Google", "bing.com": "Bing", "yahoo.com": "Yahoo",
    "duckduckgo.com": "DuckDuckGo", "brave.com": "Brave", "ecosia.org": "Ecosia",
    "qwant.com": "Qwant", "marginalia.nu": "Marginalia", "mojeek.com": "Mojeek",
    "searx.be": "SearXNG", "searxng.org": "SearXNG", "startpage.com": "Startpage",
    "search.brave.com": "Brave Search", "kagi.com": "Kagi", "you.com": "You.com",
    "phind.com": "Phind", "perplexity.ai": "Perplexity", "chatgpt.com": "ChatGPT",
    "openai.com": "OpenAI", "anthropic.com": "Anthropic", "claude.ai": "Claude",
    "google.ai": "Google AI", "gemini.google.com": "Gemini", "bard.google.com": "Gemini",
    "copilot.microsoft.com": "Copilot", "huggingface.co": "Hugging Face",
    "hf.co": "Hugging Face", "replicate.com": "Replicate", "colab.research.google.com": "Colab",
    "kaggle.com": "Kaggle", "wandb.ai": "Weights & Biases", "huggingface.co": "Hugging Face",
    "openrouter.ai": "OpenRouter", "poe.com": "Poe", "character.ai": "Character.AI",
    "midjourney.com": "Midjourney", "stability.ai": "Stability AI",
    "runwayml.com": "Runway", "leonardo.ai": "Leonardo AI", "ideogram.ai": "Ideogram",
    "elevenlabs.io": "ElevenLabs", "suno.com": "Suno", "udio.com": "Udio",
    "notebooklm.google.com": "NotebookLM", "whisper.ai": "Whisper", "civitai.com": "Civitai",
    "automatic1111.com": "Automatic1111", "comfyui.com": "ComfyUI", "oobabooga.com": "Oobabooga",
    "text-generation-webui.com": "Text Generation WebUI", "ollama.com": "Ollama",
    "lmstudio.ai": "LM Studio", "llama.com": "Llama", "mistral.ai": "Mistral",
    "deepseek.com": "DeepSeek", "qwen.ai": "Qwen", "zhipuai.cn": "Zhipu AI",
    "baidu.com": "Baidu", "ernie.baidu.com": "ERNIE", "groq.com": "Groq",
    "together.ai": "Together AI", "fireworks.ai": "Fireworks AI", "moonshot.cn": "Moonshot",
    "minimax.ai": "MiniMax", "abab.com": "MiniMax", "sparkdesk.com": "Spark Desk",
    "chatglm.cn": "ChatGLM", "kimi.com": "Kimi", "moonshotai.com": "Moonshot",
    "dify.ai": "Dify", "langchain.com": "LangChain", "langsmith.com": "LangSmith",
    "pinecone.io": "Pinecone", "weaviate.io": "Weaviate", "qdrant.com": "Qdrant",
    "chroma.com": "Chroma", "milvus.com": "Milvus", "snowflake.com": "Snowflake",
    "databricks.com": "Databricks", "confluent.io": "Confluent", "kafka.com": "Kafka",
    "spark.apache.org": "Apache Spark", "hadoop.apache.org": "Apache Hadoop",
    "flink.apache.org": "Apache Flink", "airflow.apache.org": "Apache Airflow",
    "presto.com": "Presto", "trino.io": "Trino", "clickhouse.com": "ClickHouse",
    "druid.io": "Druid", "influxdata.com": "InfluxDB", "timescale.com": "Timescale",
    "cassandra.apache.org": "Cassandra", "mariadb.org": "MariaDB", "mysql.com": "MySQL",
    "postgresql.org": "PostgreSQL", "sqlite.org": "SQLite", "mongodb.com": "MongoDB",
    "redis.com": "Redis", "memcached.org": "Memcached", "rabbitmq.com": "RabbitMQ",
    "activemq.apache.org": "ActiveMQ", "kafka.apache.org": "Apache Kafka",
    "zeromq.org": "ZeroMQ", "grpc.io": "gRPC", "protobuf.dev": "Protobuf",
    "swagger.io": "Swagger", "openapis.org": "OpenAPI", "postman.com": "Postman",
    "insomnia.rest": "Insomnia", "apifox.com": "Apifox", "hoppscotch.io": "Hoppscotch",
    "firecamp.io": "Firecamp", "httpbin.org": "httpbin", "reqbin.com": "ReqBin",
    "webhook.site": "Webhook.site", "pipedream.com": "Pipedream", "zapier.com": "Zapier",
    "make.com": "Make", "n8n.io": "n8n", "bubble.io": "Bubble", "airtable.com": "Airtable",
    "notion.com": "Notion", "coda.io": "Coda", "clickup.com": "ClickUp", "monday.com": "Monday",
    "wrike.com": "Wrike", "asana.com": "Asana", "basecamp.com": "Basecamp",
    "linear.app": "Linear", "shortcut.com": "Shortcut", "clubhouse.com": "Shortcut",
    "jira.com": "Jira", "confluence.com": "Confluence", "figma.com": "Figma",
    "sketch.com": "Sketch", "framer.com": "Framer", "webflow.com": "Webflow",
    "squarespace.com": "Squarespace", "wix.com": "Wix", "carrd.co": "Carrd",
    "linktree.com": "Linktree", "linktr.ee": "Linktree", "bio.link": "bio.link",
    "bento.me": "Bento", "beacons.ai": "Beacons", "later.com": "Later",
    "buffer.com": "Buffer", "hootsuite.com": "Hootsuite", "sproutsocial.com": "Sprout Social",
    "socialbakers.com": "Socialbakers", "brandwatch.com": "Brandwatch",
    "mention.com": "Mention", "audiense.com": "Audiense", "meltwater.com": "Meltwater",
    "talkwalker.com": "Talkwalker", "similarweb.com": "Similarweb", "semrush.com": "Semrush",
    "ahrefs.com": "Ahrefs", "moz.com": "Moz", "serpstat.com": "Serpstat",
    "majestic.com": "Majestic", "opensiteexplorer.com": "Moz", "spyfu.com": "SpyFu",
    "keywordtool.io": "Keyword Tool", "answerthepublic.com": "AnswerThePublic",
    "uberSuggest.com": "Ubersuggest", "keywordseverywhere.com": "Keywords Everywhere",
    "google.com": "Google", "bing.com": "Bing", "search.google.com": "Google Search",
    "trends.google.com": "Google Trends", "analytics.google.com": "Google Analytics",
    "ads.google.com": "Google Ads", "console.google.com": "Google Console",
    "searchconsole.google.com": "Google Search Console", "pagespeed.web.dev": "PageSpeed Insights",
    "web.dev": "web.dev", "developers.google.com": "Google Developers",
    "developer.apple.com": "Apple Developer", "docs.microsoft.com": "Microsoft Docs",
    "learn.microsoft.com": "Microsoft Learn", "developer.mozilla.org": "MDN",
    "docs.oracle.com": "Oracle Docs", "docs.aws.amazon.com": "AWS Docs",
    "docs.github.com": "GitHub Docs", "docs.docker.com": "Docker Docs",
    "learn.hashicorp.com": "HashiCorp Learn", "cloud.google.com": "Google Cloud",
    "console.aws.amazon.com": "AWS Console", "portal.azure.com": "Azure Portal",
    "console.cloud.google.com": "Google Cloud Console", "cloud.tencent.com": "Tencent Cloud",
    "aliyun.com": "Alibaba Cloud", "huaweicloud.com": "Huawei Cloud",
    "aws.amazon.com": "AWS", "azure.microsoft.com": "Azure",
    "cloud.google.com": "Google Cloud", "oracle.com": "Oracle",
    "sap.com": "SAP", "salesforce.com": "Salesforce", "hubspot.com": "HubSpot",
    "zendesk.com": "Zendesk", "intercom.com": "Intercom", "drift.com": "Drift",
    "freshworks.com": "Freshworks", "freshdesk.com": "Freshdesk", "zoho.com": "Zoho",
    "service-now.com": "ServiceNow", "workday.com": "Workday", "successfactors.com": "SAP SuccessFactors",
    "bamboohr.com": "BambooHR", "gusto.com": "Gusto", "paychex.com": "Paychex",
    "adp.com": "ADP", "intuit.com": "Intuit", "quickbooks.com": "QuickBooks",
    "turbotax.com": "TurboTax", "mint.com": "Mint", "creditkarma.com": "Credit Karma",
    "equifax.com": "Equifax", "experian.com": "Experian", "transunion.com": "TransUnion",
    "zillow.com": "Zillow", "realtor.com": "Realtor.com", "redfin.com": "Redfin",
    "trulia.com": "Trulia", "apartments.com": "Apartments.com", "rent.com": "Rent.com",
    "craigslist.org": "Craigslist", "facebookmarketplace.com": "Facebook Marketplace",
    "etsy.com": "Etsy", "offerup.com": "OfferUp", "letgo.com": "Letgo",
    "mercari.com": "Mercari", "poshmark.com": "Poshmark", "depop.com": "Depop",
    "grailed.com": "Grailed", "stockx.com": "StockX", "goat.com": "GOAT",
    "flightclub.com": "Flight Club", "kicksfinder.com": "KicksFinder",
    "footlocker.com": "Foot Locker", "finishline.com": "Finish Line", "champs.com": "Champs",
    "nike.com": "Nike", "adidas.com": "adidas", "newbalance.com": "New Balance",
    "reebok.com": "Reebok", "puma.com": "Puma", "underarmour.com": "Under Armour",
    "asics.com": "ASICS", "skechers.com": "Skechers", "crocs.com": "Crocs",
    "vans.com": "Vans", "converse.com": "Converse", "timberland.com": "Timberland",
    "columbia.com": "Columbia", "thenorthface.com": "The North Face",
    "patagonia.com": "Patagonia", "arc'teryx.com": "Arc'teryx", "marmot.com": "Marmot",
    "mammut.com": "Mammut", "salomon.com": "Salomon", "oakley.com": "Oakley",
    "ray-ban.com": "Ray-Ban", "luxottica.com": "Luxottica", "essilor.com": "Essilor",
    "zeiss.com": "Zeiss", "nikon.com": "Nikon", "canon.com": "Canon",
    "sony.com": "Sony", "panasonic.com": "Panasonic", "sharp.com": "Sharp",
    "toshiba.com": "Toshiba", "hitachi.com": "Hitachi", "fujitsu.com": "Fujitsu",
    "nec.com": "NEC", "mitsubishi.com": "Mitsubishi", "honda.com": "Honda",
    "toyota.com": "Toyota", "nissan.com": "Nissan", "hyundai.com": "Hyundai",
    "kia.com": "Kia", "ford.com": "Ford", "gm.com": "General Motors",
    "chevrolet.com": "Chevrolet", "tesla.com": "Tesla", "rivian.com": "Rivian",
    "lucidmotors.com": "Lucid", "bmw.com": "BMW", "mercedes-benz.com": "Mercedes-Benz",
    "audi.com": "Audi", "volkswagen.com": "Volkswagen", "porsche.com": "Porsche",
    "ferrari.com": "Ferrari", "lamborghini.com": "Lamborghini", "mclaren.com": "McLaren",
    "astonmartin.com": "Aston Martin", "bentleymotors.com": "Bentley",
    "rolls-royce.com": "Rolls-Royce", "bugatti.com": "Bugatti", "koenigsegg.com": "Koenigsegg",
    "pagani.com": "Pagani", "landrover.com": "Land Rover", "jaguar.com": "Jaguar",
    "volvo.com": "Volvo", "polestar.com": "Polestar", "saab.com": "Saab",
    "subaru.com": "Subaru", "mazda.com": "Mazda", "mitsubishimotors.com": "Mitsubishi Motors",
    "suzuki.com": "Suzuki", "isuzu.com": "Isuzu", "fiat.com": "Fiat",
    "alfa-romeo.com": "Alfa Romeo", "peugeot.com": "Peugeot", "citroen.com": "Citroën",
    "renault.com": "Renault", "dacia.com": "Dacia", "opel.com": "Opel",
    "vauxhall.com": "Vauxhall", "skoda.com": "Škoda", "seat.com": "SEAT",
    "cupra.com": "Cupra", "dodge.com": "Dodge", "chrysler.com": "Chrysler",
    "jeep.com": "Jeep", "ramtrucks.com": "Ram", "gmc.com": "GMC", "buick.com": "Buick",
    "cadillac.com": "Cadillac", "lincoln.com": "Lincoln", "acura.com": "Acura",
    "lexus.com": "Lexus", "infiniti.com": "Infiniti", "genesis.com": "Genesis",
    "mini.com": "MINI", "smart.com": "smart", "daimler.com": "Daimler",
    "yamaha.com": "Yamaha", "yamahamotor.com": "Yamaha Motors", "kawasaki.com": "Kawasaki",
    "ktm.com": "KTM", "harley-davidson.com": "Harley-Davidson", "ducati.com": "Ducati",
    "triumphmotorcycles.com": "Triumph", "bmwmotorrad.com": "BMW Motorrad",
    "suzukicycles.com": "Suzuki Cycles", "aprilia.com": "Aprilia", "bajajauto.com": "Bajaj Auto",
    "hero.com": "Hero MotoCorp", "tvs.com": "TVS", "royalenfield.com": "Royal Enfield",
    "vespa.com": "Vespa", "piaggio.com": "Piaggio", "bergman.com": "Bergman",
    "huawei.com": "Huawei", "xiaomi.com": "Xiaomi", "oppo.com": "OPPO",
    "vivo.com": "vivo", "realme.com": "realme", "oneplus.com": "OnePlus",
    "motorola.com": "Motorola", "nokia.com": "Nokia", "lg.com": "LG",
    "sony.com": "Sony", "sharp.com": "Sharp", "panasonic.com": "Panasonic",
    "tcl.com": "TCL", "hisense.com": "Hisense", "philips.com": "Philips",
    "sanyo.com": "Sanyo", "jvc.com": "JVC", "hitachi.com": "Hitachi",
    "toshiba.com": "Toshiba", "samsung.com": "Samsung", "appl.com": "Apple",
    "apple.com": "Apple", "google.com": "Google", "microsoft.com": "Microsoft",
    "amazon.com": "Amazon", "facebook.com": "Facebook", "netflix.com": "Netflix",
    "youtube.com": "YouTube", "instagram.com": "Instagram", "whatsapp.com": "WhatsApp",
    "telegram.org": "Telegram", "signal.org": "Signal", "discord.com": "Discord",
    "reddit.com": "Reddit", "twitter.com": "X (Twitter)", "x.com": "X (Twitter)",
    "tiktok.com": "TikTok", "snapchat.com": "Snapchat", "pinterest.com": "Pinterest",
    "linkedin.com": "LinkedIn", "spotify.com": "Spotify", "soundcloud.com": "SoundCloud",
    "deezer.com": "Deezer", "pandora.com": "Pandora", "iheart.com": "iHeartRadio",
    "tunein.com": "TuneIn", "radio.com": "Radio.com", "audacy.com": "Audacy",
    "pocketcasts.com": "Pocket Casts", "castro.com": "Castro", "overcast.fm": "Overcast",
    "podcasts.apple.com": "Apple Podcasts", "podcasts.google.com": "Google Podcasts",
    "spotify.com": "Spotify", "anchor.fm": "Spotify Anchor", "podbean.com": "Podbean",
    "buzzsprout.com": "Buzzsprout", "libsyn.com": "Libsyn", "transistor.fm": "Transistor",
    "redcircle.com": "RedCircle", "podmatch.com": "PodMatch", "podpage.com": "Podpage",
    "podtrac.com": "Podtrac", "chartable.com": "Chartable", "podchaser.com": "Podchaser",
    "fountain.fm": "Fountain", "castos.com": "Castos", "rss.com": "RSS.com",
    "captivate.fm": "Captivate", "megaphone.fm": "Megaphone", "spreaker.com": "Spreaker",
    "podcastaddict.com": "Podcast Addict", "player.fm": "Player FM", "podtail.com": "Podtail",
    "radio.net": "radio.net", "live365.com": "Live365", "somafm.com": "SomaFM",
    "bandcamp.com": "Bandcamp", "soundbetter.com": "SoundBetter", "landr.com": "LANDR",
    "mastering.com": "Mastering", "melodics.com": "Melodics", "splice.com": "Splice",
    "splice.com": "Splice", "beatport.com": "Beatport", "traxsource.com": "Traxsource",
    "bandlab.com": "BandLab", "audiotool.com": "Audiotool", "musixmatch.com": "Musixmatch",
    "genius.com": "Genius", "azlyrics.com": "AZLyrics", "lyrics.com": "Lyrics.com",
    "songlyrics.com": "SongLyrics", "musixmatch.com": "Musixmatch", "shazam.com": "Shazam",
    "soundhound.com": "SoundHound", "midomi.com": "Midomi", "whosampled.com": "WhoSampled",
    "discogs.com": "Discogs", "last.fm": "Last.fm", "rateyourmusic.com": "RateYourMusic",
    "albumoftheyear.org": "Album of the Year", "metacritic.com": "Metacritic",
    "rottentomatoes.com": "Rotten Tomatoes", "letterboxd.com": "Letterboxd",
    "trakt.tv": "Trakt", "tvguide.com": "TV Guide", "imdb.com": "IMDb",
    "filmaffinity.com": "FilmAffinity", "themoviedb.org": "TMDb",
    "thetvdb.com": "TheTVDB", "plex.tv": "Plex", "jellyfin.org": "Jellyfin",
    "emby.com": "Emby", "kodi.tv": "Kodi", "xbmc.org": "Kodi", "stremio.com": "Stremio",
    "popcorn-time.com": "Popcorn Time", "vlc.org": "VLC", "mpv.io": "mpv",
    "potplayer.com": "PotPlayer", "kmplayer.com": "KMPlayer", "gomlab.com": "GOM Player",
    "windowsmediaplayer.com": "Windows Media Player", "realplayer.com": "RealPlayer",
    "quicktime.com": "QuickTime", "itunes.com": "iTunes", "apple.com": "Apple",
    "android.com": "Android", "windows.com": "Windows", "linux.org": "Linux",
    "ubuntu.com": "Ubuntu", "debian.org": "Debian", "redhat.com": "Red Hat",
    "centos.org": "CentOS", "rockylinux.org": "Rocky Linux", "almalinux.org": "AlmaLinux",
    "fedora.org": "Fedora", "opensuse.org": "openSUSE", "archlinux.org": "Arch Linux",
    "manjaro.org": "Manjaro", "elementary.io": "elementary OS", "linuxmint.com": "Linux Mint",
    "pop-os.org": "Pop!_OS", "zorin.com": "Zorin OS", "endeavouros.com": "EndeavourOS",
    "garudalinux.org": "Garuda Linux", "nixos.org": "NixOS", "guix.gnu.org": "GNU Guix",
    "alpine.org": "Alpine", "sabayon.org": "Sabayon", "gentoo.org": "Gentoo",
    "kali.org": "Kali Linux", "parrotsec.org": "Parrot OS", "tails.net": "Tails",
    "whonix.org": "Whonix", "qubes-os.org": "Qubes OS", "schizoid.com": "Schizoid",
    "android.com": "Android", "ios.com": "iOS", "samsung.com": "Samsung",
    "pixel.com": "Google Pixel", "oneplus.com": "OnePlus", "xiaomi.com": "Xiaomi",
    "oppo.com": "OPPO", "vivo.com": "vivo", "realme.com": "realme",
    "motorola.com": "Motorola", "nokia.com": "Nokia", "lg.com": "LG",
    "sony.com": "Sony", "huawei.com": "Huawei", "honor.com": "HONOR",
    "zte.com": "ZTE", "lenovo.com": "Lenovo", "thinkpad.com": "ThinkPad",
    "dell.com": "Dell", "hp.com": "HP", "asus.com": "ASUS", "acer.com": "Acer",
    "msi.com": "MSI", "gigabyte.com": "Gigabyte", "razer.com": "Razer",
    "alienware.com": "Alienware", "rog.com": "ASUS ROG", "predator.com": "Acer Predator",
    "redmagic.com": "RedMagic", "nubia.com": "Nubia", "blackshark.com": "Black Shark",
    "poco.com": "POCO", "infinix.com": "Infinix", "tecno.com": "Tecno",
    "itel.com": "itel", "gionee.com": "Gionee", "vivo.com": "vivo",
    "honor.com": "HONOR", "huawei.com": "Huawei", "oppo.com": "OPPO",
    "vivo.com": "vivo", "xiaomi.com": "Xiaomi", "realme.com": "realme",
    "oneplus.com": "OnePlus", "motorola.com": "Motorola", "nokia.com": "Nokia",
    "lg.com": "LG", "sony.com": "Sony", "sharp.com": "Sharp", "tcl.com": "TCL",
    "hisense.com": "Hisense", "philips.com": "Philips", "sanyo.com": "Sanyo",
    "jvc.com": "JVC", "hitachi.com": "Hitachi", "toshiba.com": "Toshiba",
    "samsung.com": "Samsung", "google.com": "Google", "apple.com": "Apple",
    "microsoft.com": "Microsoft", "amazon.com": "Amazon", "facebook.com": "Facebook",
    "netflix.com": "Netflix", "youtube.com": "YouTube", "instagram.com": "Instagram",
    "whatsapp.com": "WhatsApp", "telegram.org": "Telegram", "signal.org": "Signal",
    "discord.com": "Discord", "reddit.com": "Reddit", "twitter.com": "X (Twitter)",
    "x.com": "X (Twitter)", "tiktok.com": "TikTok", "snapchat.com": "Snapchat",
    "pinterest.com": "Pinterest", "linkedin.com": "LinkedIn", "spotify.com": "Spotify",
    "soundcloud.com": "SoundCloud", "deezer.com": "Deezer", "pandora.com": "Pandora",
    "youtube.com": "YouTube", "vimeo.com": "Vimeo", "dailymotion.com": "Dailymotion",
    "twitch.tv": "Twitch", "kakaotv.com": "KakaoTV", "afreecatv.com": "AfreecaTV",
    "naver.com": "Naver", "daum.net": "Daum", "kakao.com": "Kakao",
    "kakaotalk.com": "KakaoTalk", "line.me": "LINE", "line.com": "LINE",
    "kakao.com": "Kakao", "naver.com": "Naver", "daum.net": "Daum",
    "nate.com": "Nate", "skype.com": "Skype", "teams.microsoft.com": "Microsoft Teams",
    "zoom.us": "Zoom", "webex.com": "Webex", "gotomeeting.com": "GoToMeeting",
    "join.me": "Join.me", "teamviewer.com": "TeamViewer", "anydesk.com": "AnyDesk",
    "parsec.app": "Parsec", "rustdesk.com": "RustDesk", "nomachine.com": "NoMachine",
    "vnc.com": "VNC", "tightvnc.com": "TightVNC", "ultravnc.com": "UltraVNC",
    "realvnc.com": "RealVNC", "remote.teamviewer.com": "TeamViewer", "logmein.com": "LogMeIn",
    "gotomypc.com": "GoToMyPC", "splashtop.com": "Splashtop", "chrome-remote-desktop.com": "Chrome Remote Desktop",
    "remotedesktop.google.com": "Chrome Remote Desktop", "raspberrypi.com": "Raspberry Pi",
    "raspberrypi.org": "Raspberry Pi", "arduino.cc": "Arduino", "esp32.com": "ESP32",
    "esp8266.com": "ESP8266", "espressif.com": "Espressif", "microbit.org": "micro:bit",
    "adafruit.com": "Adafruit", "sparkfun.com": "SparkFun", "dfrobot.com": "DFRobot",
    "pololu.com": "Pololu", "thinkerforge.com": "Tinkerforge", "particle.io": "Particle",
    "nvidia.com": "NVIDIA", "amd.com": "AMD", "intel.com": "Intel",
    "arm.com": "ARM", "qualcomm.com": "Qualcomm", "broadcom.com": "Broadcom",
    "mediatek.com": "MediaTek", "samsung.com": "Samsung", "tsmc.com": "TSMC",
    "globalfoundries.com": "GlobalFoundries", "smic.com": "SMIC", "umc.com": "UMC",
}


def _fetch(offset, tries=3):
    q = QUERY % (PAGE, offset)
    url = ENDPOINT + "?" + urllib.parse.urlencode({"query": q, "format": "json"})
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={
                "Accept": "application/sparql-results+json",
                "User-Agent": "xiish-site-data/0.1 (offline research; contact: local)",
            })
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)
        except Exception as e:
            print(f"  page {offset}: attempt {i + 1} failed: {e}", flush=True)
            time.sleep(3 * (i + 1))
    return None


def main():
    data = {}
    t0 = time.time()
    offset = 0
    page = 1
    while offset < MAX_ROWS and time.time() - t0 < 3600:
        j = _fetch(offset)
        if not j:
            print("no data at offset", offset, "— stopping")
            break
        bindings = j.get("results", {}).get("bindings", [])
        if not bindings:
            print("empty page at offset", offset, "— done")
            break
        for b in bindings:
            name = b.get("name", {}).get("value", "")
            site = b.get("site", {}).get("value", "")
            host = _host_clean(site)
            n = _name_clean(name)
            if not host or not n:
                continue
            prev = data.get(host)
            if prev is None or len(n) < len(prev):
                data[host] = n
        print(f"  page {page} @ offset {offset}: {len(bindings)} rows -> {len(data)} hosts "
              f"({time.time() - t0:.0f}s)", flush=True)
        offset += PAGE
        page += 1
        time.sleep(1)

    n_before = len(data)
    data.update(OVERRIDES)
    print(f"wikidata hosts: {n_before}, overrides merged: {len(OVERRIDES)}, "
          f"total: {len(data)}", flush=True)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    with open(META, "w", encoding="utf-8") as f:
        json.dump({
            "generated": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
            "source": "Wikidata P856 (CC0) + curated overrides",
            "hosts": len(data),
            "wikidata_hosts": n_before,
            "overrides": len(OVERRIDES),
        }, f, indent=1)
    print(f"wrote {OUT} ({os.path.getsize(OUT) / 1e6:.1f} MB)", flush=True)
    for probe in ["youtube.com", "www.instagram.com", "samsung.com",
                  "login.microsoftonline.com", "xda-developers.com", "tplinkwifi.net"]:
        print(f"  probe {probe!r} -> {data.get(probe, '?')}")


if __name__ == "__main__":
    main()
