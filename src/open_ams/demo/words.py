# SPDX-License-Identifier: AGPL-3.0-or-later
"""Word lists for invented names and places. Family names are made from two parts (Ash + ford), so a demo of
10,000 people has few exact repeats; any match with a real person is chance."""

GIVEN_NAMES = (
    "Aaliyah", "Abel", "Ada", "Adrian", "Aisha", "Alan", "Alexander", "Alice", "Amara", "Amir", "Ana", "Andre",
    "Angela", "Anil", "Anna", "Ari", "Arjun", "Astrid", "Ava", "Beatrice", "Ben", "Bianca", "Bram", "Bruno", "Camila",
    "Carlos", "Carmen", "Chen", "Chloe", "Clara", "Daniel", "Dario", "David", "Deepa", "Diana", "Diego", "Elena",
    "Eli", "Elif", "Elizabeth", "Emeka", "Emil", "Emma", "Erik", "Esther", "Ethan", "Eva", "Farah", "Felix", "Fiona",
    "Gabriel", "Grace", "Hana", "Hannah", "Hassan", "Helen", "Hiro", "Ines", "Ingrid", "Isaac", "Isabel", "Ivan",
    "Jacob", "Jamal", "James", "Jana", "Javier", "Jennifer", "Jin", "Joanna", "Jonas", "Jorge", "Joseph", "Julia",
    "Kai", "Karin", "Katherine", "Kenji", "Kofi", "Lars", "Laura", "Leila", "Leo", "Liam", "Lina", "Lucia", "Luis",
    "Maya", "Malik", "Marco", "Margaret", "Maria", "Mateo", "Matthew", "Mei", "Michael", "Mina", "Mohammed", "Nadia",
    "Naomi", "Nathan", "Nia", "Nikolai", "Nina", "Noah", "Nora", "Olga", "Omar", "Oscar", "Pablo", "Patricia",
    "Paul", "Priya", "Rafael", "Rahul", "Rebecca", "Robert", "Rosa", "Ruth", "Sam", "Samuel", "Sara", "Sean", "Sofia",
    "Sophie", "Stefan", "Susan", "Tariq", "Teresa", "Thomas", "Tomas", "Uma", "Valentina", "Victor", "Vikram",
    "William", "Yara", "Yusuf", "Zara", "Zoe",
)  # fmt: skip

# Short forms people go by; a few demo people have one as their preferred name.
SHORT_NAMES = {
    "Alexander": "Alex", "Elizabeth": "Liz", "Jennifer": "Jen", "Katherine": "Kate", "Margaret": "Maggie",
    "Matthew": "Matt", "Michael": "Mike", "Patricia": "Pat", "Rebecca": "Becky", "Robert": "Bob", "Samuel": "Sam",
    "Thomas": "Tom", "William": "Will", "Daniel": "Dan", "Joseph": "Joe", "Valentina": "Vale",
}  # fmt: skip

FAMILY_PREFIXES = (
    "Ash", "Bel", "Bram", "Brook", "Cal", "Clay", "Cran", "Dal", "Dun", "Elm", "Fair", "Fen", "Gold", "Green", "Hal",
    "Hart", "Hazel", "Hep", "Holl", "Kel", "Ken", "Lang", "Lock", "Lyn", "Mar", "Mill", "Moor", "Nor", "North",
    "Oak", "Ord", "Pen", "Pres", "Rad", "Red", "Ross", "Rye", "Sand", "Shel", "Stan", "Stone", "Strat", "Thorn",
    "Wal", "West", "Whit", "Wick", "Win", "Wood", "Yar",
)  # fmt: skip
FAMILY_SUFFIXES = (
    "bury", "by", "combe", "cott", "croft", "dale", "den", "field", "ford", "gate", "ham", "holm", "hurst", "land",
    "ley", "low", "mere", "more", "ridge", "shaw", "stead", "thorpe", "ton", "well", "wick", "wood", "worth", "wyn",
)  # fmt: skip

STREETS = (
    "Maple", "Cedar", "Oak", "Willow", "Birch", "Elm", "Pine", "Juniper", "Linden", "Aspen", "Chestnut", "Hawthorn",
    "Meadow", "River", "Lake", "Hill", "Orchard", "Harbor", "Mill", "Spring", "Station", "Church", "Market", "Park",
    "Garden", "Forest", "Ridge", "Valley", "Summit", "Bridge",
)  # fmt: skip
STREET_TYPES = ("Street", "Avenue", "Road", "Lane", "Drive", "Court", "Way", "Place", "Boulevard", "Terrace")

# Invented towns and the first three digits of their postal codes.
TOWNS = (
    ("Riverbend", "990"), ("Eastfield", "991"), ("Millbrook", "992"), ("Oak Hollow", "993"), ("Stonebridge", "994"),
    ("Fairhaven", "995"), ("Northgate", "996"), ("Willow Creek", "997"), ("Cedar Falls Crossing", "998"),
    ("Harbor Point", "999"),
)  # fmt: skip

FIRM_WORDS = ("Group", "Partners", "Associates", "& Co.", "Consulting", "Services", "Advisors", "Collective")

PRACTICE_AREAS = ("Education", "Research", "Consulting", "Industry", "Government", "Non-profit")
