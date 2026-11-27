import sys
from app import get_db_connection, init_db

# 9 real heritage places across Karnataka.
# Specific dates, heights, or counts marked "# verify" should be double-checked
# against official ASI / Karnataka Tourism records before final publication.
SEED_PLACES = [
    {
        "name": "Group of Monuments at Hampi",
        "district": "Vijayanagara",
        "region": "North Karnataka",
        "category": "Monuments & Ruins",
        "era": "Vijayanagara Empire (14th–16th century)",
        "short_summary": "Granite boulder landscapes and stone temples along the Tungabhadra River, once the capital of the Vijayanagara Empire.",
        "description": (
            "Set amidst dramatic granite boulders and riverside groves on the banks of the Tungabhadra River, "
            "Hampi served as the sprawling capital of the Vijayanagara Empire from the fourteenth to the sixteenth century.\n"
            "The site encompasses sacred temple complexes such as the Virupaksha Temple and the Vittala Temple—renowned for its stone chariot "
            "and carved musical pillars—alongside royal enclosures including the Lotus Mahal, Queen's Bath, and Elephant Stables.\n"
            "Recognized as a UNESCO World Heritage Site, Hampi preserves civic waterworks, bazaars, and monumental Dravidian architecture."
        ),  # verify: UNESCO World Heritage inscription year (commonly cited as 1986)
        "highlights": "Virupaksha Temple, Vittala Temple Stone Chariot, Lotus Mahal, Elephant Stables",
        "best_time": "October to February",
        "submitted_by": "Editorial Desk",
    },
    {
        "name": "Group of Monuments at Pattadakal",
        "district": "Bagalkot",
        "region": "North Karnataka",
        "category": "Temples & Architecture",
        "era": "Badami Chalukya Dynasty (7th–8th century)",
        "short_summary": "A UNESCO-listed temple complex on the Malaprabha River uniting northern Nagara and southern Dravida architectural styles.",
        "description": (
            "Located along the Malaprabha River in northern Karnataka, Pattadakal was a major ceremonial centre of the Badami Chalukya dynasty.\n"
            "Builders here experimented side by side with Nagara curvilinear towers and Dravida stepped pyramidal vimanas, creating a rare textbook "
            "of early Indian temple architecture within a single enclosure.\n"
            "Notable shrines include the Virupaksha Temple—built during the reign of Vikramaditya II—and the adjacent Mallikarjuna and Papanatha temples."
        ),  # verify: UNESCO World Heritage inscription year (commonly cited as 1987) and exact patron queen names
        "highlights": "Virupaksha Temple, Mallikarjuna Temple, Papanatha Temple, Nagara-Dravida fusion towers",
        "best_time": "October to March",
        "submitted_by": "Editorial Desk",
    },
    {
        "name": "Badami Cave Temples",
        "district": "Bagalkot",
        "region": "North Karnataka",
        "category": "Rock-Cut Caves",
        "era": "Badami Chalukya Dynasty (6th–7th century)",
        "short_summary": "Four sandstone rock-cut cave temples carved into a cliff overlooking Agastya Lake in the early Chalukya capital of Vatapi.",
        "description": (
            "Carved directly into the red sandstone cliffs of ancient Vatapi (modern Badami), these four rock-cut cave temples overlook the stepped banks of Agastya Lake.\n"
            "Three caves are dedicated to Hindu traditions—featuring reliefs of Shiva, Vishnu, and Narasimha—while the fourth is a Jain cave featuring carvings of Tirthankaras.\n"
            "Stepped stone pathways connect the cliffside caves with hilltop fort walls and the Bhootanatha temples reflected in the water below."
        ),  # verify: exact completion date of Cave 3 inscription (commonly cited as 578 CE)
        "highlights": "Four cliffside rock-cut caves, Agastya Lake, Bhootanatha Temple group",
        "best_time": "October to February",
        "submitted_by": "Editorial Desk",
    },
    {
        "name": "Chennakeshava Temple, Belur",
        "district": "Hassan",
        "region": "Southern Karnataka",
        "category": "Temples & Architecture",
        "era": "Hoysala Empire (12th century)",
        "short_summary": "A 12th-century Hoysala soapstone temple celebrated for its star-shaped platform, lathe-turned pillars, and bracket sculptures.",
        "description": (
            "Standing on the banks of the Yagachi River in Hassan district, the Chennakeshava Temple at Belur was commissioned under Hoysala king Vishnuvardhana.\n"
            "Constructed from dark chloritic schist (soapstone), the temple rests on a raised star-shaped jagati platform designed for open-air circumambulation.\n"
            "Inside and out, artisans carved intricate madanika (bracket) figures, perforated stone screens, and polished pillars that showcase the maturity of Hoysala craftsmanship."
        ),  # verify: commissioning year (commonly cited as 1117 CE) and UNESCO listing year (2023)
        "highlights": "Stellate jagati platform, Madanika bracket figures, Narasimha pillar, Gravity pillar in courtyard",
        "best_time": "October to March",
        "submitted_by": "Editorial Desk",
    },
    {
        "name": "Hoysaleswara Temple, Halebidu",
        "district": "Hassan",
        "region": "Southern Karnataka",
        "category": "Temples & Architecture",
        "era": "Hoysala Empire (12th century)",
        "short_summary": "A twin-shrined Shiva temple in the former Hoysala capital of Dwarasamudra, wrapped in continuous narrative stone friezes.",
        "description": (
            "Built in Halebidu—historically Dwarasamudra, the royal capital of the Hoysala Empire—the Hoysaleswara Temple features two interconnected sanctums dedicated to Shiva.\n"
            "Its outer walls are encircled by horizontal bands of soapstone sculpture depicting elephants, lions, scrollwork, and scenes from Indian epics.\n"
            "Twin Nandi pavilions face the eastern entrances, preserving monumental monolithic bulls carved with fine ornamental detail."
        ),  # verify: construction span (~1121–1160 CE) and UNESCO listing year (2023)
        "highlights": "Twin Shiva shrines, continuous narrative wall friezes, twin Nandi mandapas",
        "best_time": "October to March",
        "submitted_by": "Editorial Desk",
    },
    {
        "name": "Shravanabelagola",
        "district": "Hassan",
        "region": "Southern Karnataka",
        "category": "Sacred & Monolithic Sites",
        "era": "Western Ganga Dynasty (10th century)",
        "short_summary": "A major Jain pilgrimage town framed by Chandragiri and Vindhyagiri hills, crowned by the monolithic statue of Bahubali.",
        "description": (
            "Nestled between the granite hills of Chandragiri and Vindhyagiri, Shravanabelagola has been one of southern India's foremost centres of Jain learning for over a millennium.\n"
            "Atop Vindhyagiri Hill stands the monolithic granite statue of Gommateshwara (Bahubali), commissioned by the Western Ganga minister and commander Chavundaraya.\n"
            "Every twelve years, devotees gather at the hilltop enclosure for the Mahamastakabhisheka ceremony."
        ),  # verify: exact installation year (~981 CE), statue height (~57 ft / 17.5 m), and step count to Vindhyagiri
        "highlights": "Monolithic Gommateshwara statue, Vindhyagiri stone steps, Chandragiri basadis",
        "best_time": "October to February",
        "submitted_by": "Editorial Desk",
    },
    {
        "name": "Mysuru Palace (Amba Vilas)",
        "district": "Mysuru",
        "region": "Southern Karnataka",
        "category": "Palaces & Forts",
        "era": "Wadiyar Dynasty (rebuilt early 20th century)",
        "short_summary": "The ceremonial seat of the Wadiyar dynasty, blending Indo-Saracenic domes, stained-glass halls, and carved teakwood doors.",
        "description": (
            "Located at the heart of Mysuru, Amba Vilas Palace served as the official residence of the Wadiyar rulers of the Kingdom of Mysore.\n"
            "After an older wooden structure was damaged by fire in the late nineteenth century, the present stone palace was designed in the Indo-Saracenic style by architect Henry Irwin.\n"
            "Its interiors feature the pillared Durbar Hall, the octagonal Kalyana Mantapa with stained-glass ceilings, and silver-plated ceremonial doors."
        ),  # verify: rebuild years (commonly cited as 1897–1912)
        "highlights": "Kalyana Mantapa stained glass, Durbar Hall, Dasara illumination, Palace Armory",
        "best_time": "September to February (especially during Mysuru Dasara)",
        "submitted_by": "Editorial Desk",
    },
    {
        "name": "Gol Gumbaz",
        "district": "Vijayapura",
        "region": "North Karnataka",
        "category": "Monuments & Ruins",
        "era": "Adil Shahi Dynasty (17th century)",
        "short_summary": "The 17th-century mausoleum of Mohammed Adil Shah in Vijayapura, famed for its vast unsupported dome and Whispering Gallery.",
        "description": (
            "Rising above the plains of Vijayapura (formerly Bijapur), Gol Gumbaz is the monumental mausoleum of Sultan Mohammed Adil Shah of the Adil Shahi dynasty.\n"
            "Its dark basalt cube is anchored by four seven-storeyed octagonal corner towers and crowned by a massive hemispherical dome built without central pillars.\n"
            "Inside the base of the dome runs the circular Whispering Gallery, where even faint footsteps and soft whispers carry clearly across the vast chamber."
        ),  # verify: completion year (~1656 CE) and exact external dome diameter (~44 m)
        "highlights": "Central unsupported dome, Whispering Gallery acoustics, octagonal corner towers",
        "best_time": "November to February",
        "submitted_by": "Editorial Desk",
    },
    {
        "name": "Chitradurga Fort",
        "district": "Chitradurga",
        "region": "Central Karnataka",
        "category": "Palaces & Forts",
        "era": "Nayakas of Chitradurga (17th–18th century)",
        "short_summary": "A sprawling granite hill fortress with seven concentric defensive walls, rock-cut reservoirs, and steep stone bastions.",
        "description": (
            "Known locally as Yelu Suttina Kote—the fort of seven circles—Chitradurga Fort winds across boulder-strewn granite hills in central Karnataka.\n"
            "Expanded primarily by the Nayakas of Chitradurga and later strengthened in the eighteenth century, the fortress combines natural rock formations with defensive stone gateways and watchtowers.\n"
            "Engineers linked the hillside slopes with rainwater harvesting tanks so the garrison could withstand prolonged sieges, remembered today alongside the story of Onake Obavva."
        ),  # verify: total number of gateways, temples, and interconnected water tanks within the fort
        "highlights": "Seven concentric ramparts, Onake Obavva's passage, Hidimbeshwara Temple, rock-cut water tanks",
        "best_time": "October to February",
        "submitted_by": "Editorial Desk",
    },
]

# 2 sample editorial articles
SEED_ARTICLES = [
    {
        "title": "Carved in Soapstone: How the Hoysalas Changed Temple Architecture",
        "subtitle": "From star-shaped platforms to fine jewelry-like stone reliefs across Belur and Halebidu.",
        "author": "Heritage Editorial Desk",
        "topic": "Architecture",
        "related_place": "Chennakeshava Temple, Belur & Hoysaleswara Temple, Halebidu",
        "content": (
            "Travellers arriving in Hassan district often notice an immediate shift in stone colour and texture compared to the granite ruins of Hampi or the red sandstone cliffs of Badami. "
            "Between the eleventh and fourteenth centuries, Hoysala builders turned to chloritic schist—commonly called soapstone—quarried locally across southern Karnataka.\n"
            "Because soapstone is relatively soft when freshly quarried and hardens over time upon exposure to air, sculptors could carve deep undercuts, delicate garlands, and finely turned pillars that resemble metalwork or ivory carving.\n"
            "Equally distinctive is the Hoysala ground plan. Rather than placing shrines at ground level, architects elevated the temple onto a broad, star-shaped platform called a jagati. "
            "The jagati follows the zig-zag outline of the sanctum walls, creating an open stone terrace where visitors walk around the monument while viewing the horizontal narrative friezes at eye level.\n"
            "At Belur and Halebidu, these friezes read like stone manuscripts: rows of marching elephants at the base represent strength, followed by mythical makaras, scrollwork, and scenes from classical epics."
        ),  # verify: exact century span for peak Hoysala temple construction (commonly cited as 11th–14th century)
    },
    {
        "title": "Along the Malaprabha: Badami, Aihole, and Pattadakal",
        "subtitle": "How one river valley in northern Karnataka became an open-air laboratory for Indian temple design.",
        "author": "Heritage Editorial Desk",
        "topic": "Dynasties & History",
        "related_place": "Pattadakal & Badami Cave Temples",
        "content": (
            "Follow the Malaprabha River across Bagalkot district and three settlements appear within a short journey of one another: Badami, Aihole, and Pattadakal. "
            "Together, they trace how early Chalukya architects moved from excavating cliffs to assembling free-standing stone temples.\n"
            "At Badami, rock-cut cave temples carved into towering sandstone bluffs show how builders adapted timber-hall layouts directly into living rock, framing deep pillared verandas with bold mythological reliefs.\n"
            "Downriver at Pattadakal, structural sandstone architecture reached a celebratory synthesis. Royal patrons invited master builders versed in both the northern Nagara idiom and the southern Dravida tradition, "
            "allowing curved shikharas and tiered vimanas to stand side by side within the same sacred compound.\n"
            "Reading these three sites together reveals not a single fixed style, but centuries of dialogue between regional guilds, local stone, and royal patronage."
        ),  # verify: travel distances and exact chronological ordering of individual shrines in Aihole vs Pattadakal
    },
]


def seed_database(reset=False):
    """Populate SQLite with verified Karnataka places and sample articles."""
    init_db()
    conn = get_db_connection()

    with conn:
        if reset:
            conn.execute("DELETE FROM places")
            conn.execute("DELETE FROM articles")
            conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('places', 'articles')")

        places_added = 0
        for place in SEED_PLACES:
            existing = conn.execute(
                "SELECT id FROM places WHERE name = ?", (place["name"],)
            ).fetchone()
            if existing:
                continue
            conn.execute(
                """
                INSERT INTO places (
                    name, district, region, category, era,
                    short_summary, description, highlights, best_time,
                    image_path, submitted_by, approved
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, 1)
                """,
                (
                    place["name"],
                    place["district"],
                    place["region"],
                    place["category"],
                    place["era"],
                    place["short_summary"],
                    place["description"],
                    place["highlights"],
                    place["best_time"],
                    place["submitted_by"],
                ),
            )
            places_added += 1

        articles_added = 0
        for article in SEED_ARTICLES:
            existing = conn.execute(
                "SELECT id FROM articles WHERE title = ?", (article["title"],)
            ).fetchone()
            if existing:
                continue
            conn.execute(
                """
                INSERT INTO articles (
                    title, subtitle, author, topic, related_place,
                    content, image_path, approved
                )
                VALUES (?, ?, ?, ?, ?, ?, NULL, 1)
                """,
                (
                    article["title"],
                    article["subtitle"],
                    article["author"],
                    article["topic"],
                    article["related_place"],
                    article["content"],
                ),
            )
            articles_added += 1

    conn.close()
    print(f"Seed complete: added {places_added} places and {articles_added} articles.")


if __name__ == "__main__":
    should_reset = "--reset" in sys.argv
    seed_database(reset=should_reset)
