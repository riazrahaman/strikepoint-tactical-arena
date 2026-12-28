"""Strikepoint: who the six operators are and what they wear. Colours of cloth are in sp_operator_textures.py."""

OPERATORS = {
    "OP01_Assault": {
        "gender": "female", "race": "african", "muscle": 0.72, "weight": 0.45, "skin": "young_african_female", "eyes": "brown",
        "hair_color": (0.045, 0.035, 0.03), "braid": True, "shirt": "Multicam", "trousers": "Multicam", "gear": "Coyote", "hard": "Tan",
        "head": "helmet", "extras": ("nvg", "headset", "holster"), "pack": "medium", "antenna": True,
    },
    "OP02_Recon": {
        "gender": "male", "race": "asian", "muscle": 0.75, "weight": 0.45, "skin": "young_asian_male", "eyes": "brown",
        "hair_color": (0.05, 0.04, 0.035), "shirt": "Desert", "trousers": "Desert", "gear": "Tan", "hard": "Tan",
        "head": "cap", "extras": ("headset", "eyewear", "light_rig"), "rolled_sleeves": True, "pack": "radio", "antenna": True,
    },
    "OP03_Medic": {
        "gender": "female", "race": "caucasian", "muscle": 0.68, "weight": 0.45, "skin": "young_caucasian_female", "eyes": "blue",
        "hair_color": (0.55, 0.42, 0.25), "braid": True, "shirt": "Grey", "trousers": "Navy", "gear": "Black", "hard": "Grey",
        "head": "helmet", "extras": ("goggles", "cross"), "pack": "medium",
    },
    "OP04_Heavy": {
        "gender": "male", "race": "caucasian", "muscle": 0.98, "weight": 0.66, "skin": "middleage_caucasian_male", "eyes": "grey",
        "hair_color": (0.17, 0.11, 0.07), "beard": 0.95, "shirt": "Olive", "trousers": "Olive", "gear": "OliveDark", "hard": "OliveDark",
        "head": "helmet", "extras": ("visor", "shoulders", "headset"), "pack": "large",
    },
    "OP05_Sniper": {
        "gender": "female", "race": "caucasian", "muscle": 0.68, "weight": 0.42, "skin": "young_caucasian_female2", "eyes": "green",
        "hair_color": (0.10, 0.065, 0.045), "braid": True, "shirt": "Woodland", "trousers": "Woodland", "gear": "Olive", "hard": "Woodland",
        "head": "boonie", "extras": ("scarf", "light_rig"), "pack": "medium",
    },
    "OP06_Breacher": {
        "gender": "male", "race": "caucasian", "muscle": 0.9, "weight": 0.56, "skin": "young_caucasian_male", "eyes": "brown",
        "hair_color": (0.08, 0.055, 0.04), "beard": 0.9, "shirt": "Coyote", "trousers": "Coyote", "gear": "Coyote", "hard": "Coyote",
        "head": "helmet", "extras": ("nvg", "headset", "shells", "tool"), "pack": "radio", "antenna": True,
    },
}

# Skins to pick from on the home screen: name, shirt, trousers, gear, hard parts. The first is what the operator wears by default.
# Riaz asked for 5 on the men and 10 on the women, all free. The home screen has room for 4 per operator.
SKINS = {
    "OP01_Assault": (("Multicam", "Multicam", "Multicam", "Coyote", "Tan"), ("Dune", "Desert", "Desert", "Tan", "Tan"), ("Midnight", "Black", "Black", "Black", "Black"),
                     ("Downtown", "Urban", "Urban", "Black", "Grey")),
    "OP02_Recon": (("Dune", "Desert", "Desert", "Tan", "Tan"), ("Harbor", "Grey", "Navy", "Black", "Navy")),
    "OP03_Medic": (("Field Medic", "Grey", "Navy", "Black", "Grey"), ("Ranger", "Olive", "Olive", "OliveDark", "OliveDark"), ("Sandstorm", "Tan", "Desert", "Coyote", "Tan")),
    "OP04_Heavy": (("Iron Olive", "Olive", "Olive", "OliveDark", "OliveDark"), ("Blackout", "Black", "Black", "Black", "Black")),
    "OP05_Sniper": (("Forest", "Woodland", "Woodland", "Olive", "Woodland"), ("Slate", "Grey", "Grey", "Black", "Black"), ("Arctic", "Arctic", "Arctic", "Grey", "Arctic")),
    "OP06_Breacher": (("Coyote", "Coyote", "Coyote", "Coyote", "Coyote"),),
}

# What each of them holds in pictures. In the game anyone can carry any weapon.
CARRIES = {"OP01_Assault": "W01_M4A1", "OP02_Recon": "W03_MP9C", "OP03_Medic": "W01_M4A1", "OP04_Heavy": "W04_LMG249", "OP05_Sniper": "W05_Sniper338", "OP06_Breacher": "W06_Shotgun"}

# What the menu says, and the weapons a new player starts with
ROLES = {
    "OP01_Assault": ("Operator 01", "Assault", "W01_M4A1", "W06_Shotgun"), "OP02_Recon": ("Operator 02", "Recon", "W02_DMR762", "W03_MP9C"),
    "OP03_Medic": ("Operator 03", "Medic", "W01_M4A1", "W03_MP9C"), "OP04_Heavy": ("Operator 04", "Heavy", "W04_LMG249", "W06_Shotgun"),
    "OP05_Sniper": ("Operator 05", "Sniper", "W05_Sniper338", "W03_MP9C"), "OP06_Breacher": ("Operator 06", "Breacher", "W01_M4A1", "W06_Shotgun"),
}

# sRGB, for the skin buttons
SWATCHES = {
    "Multicam": (138, 124, 92), "Desert": (178, 154, 118), "Woodland": (74, 80, 50), "Olive": (86, 87, 58), "OliveDark": (62, 65, 43),
    "Coyote": (136, 107, 74), "Tan": (160, 137, 102), "Grey": (112, 116, 118), "Navy": (42, 47, 56), "Black": (28, 29, 31),
    "Urban": (106, 110, 114), "Arctic": (206, 210, 212),
}
