from django.db import migrations

ROWS = [
  [
    "fabric",
    "Cotton",
    "FAB001",
    ""
  ],
  [
    "fabric",
    "Pure Silk",
    "FAB002",
    ""
  ],
  [
    "fabric",
    "Art Silk",
    "FAB003",
    ""
  ],
  [
    "fabric",
    "Raw Silk",
    "FAB004",
    ""
  ],
  [
    "fabric",
    "Tussar Silk",
    "FAB005",
    ""
  ],
  [
    "fabric",
    "Dupion Silk",
    "FAB006",
    ""
  ],
  [
    "fabric",
    "Organza",
    "FAB007",
    ""
  ],
  [
    "fabric",
    "Chiffon",
    "FAB008",
    ""
  ],
  [
    "fabric",
    "Georgette",
    "FAB009",
    ""
  ],
  [
    "fabric",
    "Crepe",
    "FAB010",
    ""
  ],
  [
    "fabric",
    "Satin",
    "FAB011",
    ""
  ],
  [
    "fabric",
    "Velvet",
    "FAB012",
    ""
  ],
  [
    "fabric",
    "Linen",
    "FAB013",
    ""
  ],
  [
    "fabric",
    "Rayon",
    "FAB014",
    ""
  ],
  [
    "fabric",
    "Viscose",
    "FAB015",
    ""
  ],
  [
    "fabric",
    "Polyester",
    "FAB016",
    ""
  ],
  [
    "fabric",
    "Nylon",
    "FAB017",
    ""
  ],
  [
    "fabric",
    "Modal",
    "FAB018",
    ""
  ],
  [
    "fabric",
    "Muslin",
    "FAB019",
    ""
  ],
  [
    "fabric",
    "Chanderi",
    "FAB020",
    ""
  ],
  [
    "fabric",
    "Tissue",
    "FAB021",
    ""
  ],
  [
    "fabric",
    "Net",
    "FAB022",
    ""
  ],
  [
    "fabric",
    "Lace",
    "FAB023",
    ""
  ],
  [
    "fabric",
    "Denim",
    "FAB024",
    ""
  ],
  [
    "fabric",
    "Jersey",
    "FAB025",
    ""
  ],
  [
    "fabric",
    "Lycra / Elastane",
    "FAB026",
    ""
  ],
  [
    "fabric",
    "Khadi",
    "FAB027",
    ""
  ],
  [
    "fabric",
    "Cotton Silk",
    "FAB028",
    ""
  ],
  [
    "fabric",
    "Linen Cotton",
    "FAB029",
    ""
  ],
  [
    "fabric",
    "Silk Blend",
    "FAB030",
    ""
  ],
  [
    "fabric",
    "Cotton Blend",
    "FAB031",
    ""
  ],
  [
    "fabric",
    "Polyester Blend",
    "FAB032",
    ""
  ],
  [
    "fabric",
    "Brocade",
    "FAB033",
    ""
  ],
  [
    "fabric",
    "Jacquard",
    "FAB034",
    ""
  ],
  [
    "fabric",
    "Wool",
    "FAB035",
    ""
  ],
  [
    "fabric",
    "Acrylic",
    "FAB036",
    ""
  ],
  [
    "fabric",
    "Bamboo",
    "FAB037",
    ""
  ],
  [
    "fabric",
    "Lyocell",
    "FAB038",
    ""
  ],
  [
    "fabric",
    "Viscose Blend",
    "FAB039",
    ""
  ],
  [
    "fabric",
    "Other",
    "FAB040",
    ""
  ],
  [
    "design",
    "Plain / Solid",
    "DES001",
    ""
  ],
  [
    "design",
    "Floral",
    "DES002",
    ""
  ],
  [
    "design",
    "Paisley",
    "DES003",
    ""
  ],
  [
    "design",
    "Geometric",
    "DES004",
    ""
  ],
  [
    "design",
    "Abstract",
    "DES005",
    ""
  ],
  [
    "design",
    "Stripes",
    "DES006",
    ""
  ],
  [
    "design",
    "Checks",
    "DES007",
    ""
  ],
  [
    "design",
    "Polka Dots",
    "DES008",
    ""
  ],
  [
    "design",
    "Traditional Motifs",
    "DES009",
    ""
  ],
  [
    "design",
    "Temple Motifs",
    "DES010",
    ""
  ],
  [
    "design",
    "Peacock Motifs",
    "DES011",
    ""
  ],
  [
    "design",
    "Animal Motifs",
    "DES012",
    ""
  ],
  [
    "design",
    "Botanical",
    "DES013",
    ""
  ],
  [
    "design",
    "Digital Print",
    "DES014",
    ""
  ],
  [
    "design",
    "Block Print",
    "DES015",
    ""
  ],
  [
    "design",
    "Screen Print",
    "DES016",
    ""
  ],
  [
    "design",
    "Kalamkari",
    "DES017",
    ""
  ],
  [
    "design",
    "Ikat",
    "DES018",
    ""
  ],
  [
    "design",
    "Bandhani",
    "DES019",
    ""
  ],
  [
    "design",
    "Leheriya",
    "DES020",
    ""
  ],
  [
    "design",
    "Batik",
    "DES021",
    ""
  ],
  [
    "design",
    "Tie-Dye",
    "DES022",
    ""
  ],
  [
    "design",
    "Ombre",
    "DES023",
    ""
  ],
  [
    "design",
    "Embroidery",
    "DES024",
    ""
  ],
  [
    "design",
    "Thread Work",
    "DES025",
    ""
  ],
  [
    "design",
    "Zari Work",
    "DES026",
    ""
  ],
  [
    "design",
    "Zardosi Work",
    "DES027",
    ""
  ],
  [
    "design",
    "Sequin Work",
    "DES028",
    ""
  ],
  [
    "design",
    "Mirror Work",
    "DES029",
    ""
  ],
  [
    "design",
    "Stone Work",
    "DES030",
    ""
  ],
  [
    "design",
    "Bead Work",
    "DES031",
    ""
  ],
  [
    "design",
    "Cut Work",
    "DES032",
    ""
  ],
  [
    "design",
    "Chikankari",
    "DES033",
    ""
  ],
  [
    "design",
    "Kantha Work",
    "DES034",
    ""
  ],
  [
    "design",
    "Schiffli",
    "DES035",
    ""
  ],
  [
    "design",
    "Jacquard Woven",
    "DES036",
    ""
  ],
  [
    "design",
    "Brocade Woven",
    "DES037",
    ""
  ],
  [
    "design",
    "Butta",
    "DES038",
    ""
  ],
  [
    "design",
    "All-over Motifs",
    "DES039",
    ""
  ],
  [
    "design",
    "Border Design",
    "DES040",
    ""
  ],
  [
    "design",
    "Contrast Border",
    "DES041",
    ""
  ],
  [
    "design",
    "Patchwork",
    "DES042",
    ""
  ],
  [
    "design",
    "Appliqué",
    "DES043",
    ""
  ],
  [
    "design",
    "Self Design",
    "DES044",
    ""
  ],
  [
    "design",
    "Textured",
    "DES045",
    ""
  ],
  [
    "design",
    "Ribbed",
    "DES046",
    ""
  ],
  [
    "design",
    "Pleated",
    "DES047",
    ""
  ],
  [
    "design",
    "Colour Block",
    "DES048",
    ""
  ],
  [
    "design",
    "Printed and Embroidered",
    "DES049",
    ""
  ],
  [
    "design",
    "Other",
    "DES050",
    ""
  ],
  [
    "colour",
    "White",
    "#FFFFFF",
    "White & Neutral"
  ],
  [
    "colour",
    "Off White",
    "#FAF9F6",
    "White & Neutral"
  ],
  [
    "colour",
    "Ivory",
    "#FFFFF0",
    "White & Neutral"
  ],
  [
    "colour",
    "Cream",
    "#FFFDD0",
    "White & Neutral"
  ],
  [
    "colour",
    "Beige",
    "#D8C3A5",
    "White & Neutral"
  ],
  [
    "colour",
    "Champagne",
    "#F7E7CE",
    "White & Neutral"
  ],
  [
    "colour",
    "Sand",
    "#C2B280",
    "White & Neutral"
  ],
  [
    "colour",
    "Taupe",
    "#988477",
    "White & Neutral"
  ],
  [
    "colour",
    "Black",
    "#000000",
    "Black & Grey"
  ],
  [
    "colour",
    "Charcoal",
    "#36454F",
    "Black & Grey"
  ],
  [
    "colour",
    "Dark Grey",
    "#555555",
    "Black & Grey"
  ],
  [
    "colour",
    "Grey",
    "#808080",
    "Black & Grey"
  ],
  [
    "colour",
    "Light Grey",
    "#D3D3D3",
    "Black & Grey"
  ],
  [
    "colour",
    "Silver",
    "#C0C0C0",
    "Black & Grey"
  ],
  [
    "colour",
    "Red",
    "#FF0000",
    "Red"
  ],
  [
    "colour",
    "Scarlet",
    "#FF2400",
    "Red"
  ],
  [
    "colour",
    "Crimson",
    "#DC143C",
    "Red"
  ],
  [
    "colour",
    "Maroon",
    "#800000",
    "Red"
  ],
  [
    "colour",
    "Wine",
    "#722F37",
    "Red"
  ],
  [
    "colour",
    "Burgundy",
    "#800020",
    "Red"
  ],
  [
    "colour",
    "Brick Red",
    "#CB4154",
    "Red"
  ],
  [
    "colour",
    "Rust",
    "#B7410E",
    "Red"
  ],
  [
    "colour",
    "Cherry Red",
    "#990F02",
    "Red"
  ],
  [
    "colour",
    "Pink",
    "#FFC0CB",
    "Pink"
  ],
  [
    "colour",
    "Baby Pink",
    "#F4C2C2",
    "Pink"
  ],
  [
    "colour",
    "Rose Pink",
    "#FF66CC",
    "Pink"
  ],
  [
    "colour",
    "Dusty Pink",
    "#D4A0A7",
    "Pink"
  ],
  [
    "colour",
    "Hot Pink",
    "#FF69B4",
    "Pink"
  ],
  [
    "colour",
    "Rani Pink",
    "#E60073",
    "Pink"
  ],
  [
    "colour",
    "Magenta",
    "#FF00FF",
    "Pink"
  ],
  [
    "colour",
    "Fuchsia",
    "#C154C1",
    "Pink"
  ],
  [
    "colour",
    "Onion Pink",
    "#B784A7",
    "Pink"
  ],
  [
    "colour",
    "Blush",
    "#DE98A4",
    "Pink"
  ],
  [
    "colour",
    "Orange",
    "#FFA500",
    "Orange"
  ],
  [
    "colour",
    "Peach",
    "#FFE5B4",
    "Orange"
  ],
  [
    "colour",
    "Coral",
    "#FF7F50",
    "Orange"
  ],
  [
    "colour",
    "Salmon",
    "#FA8072",
    "Orange"
  ],
  [
    "colour",
    "Burnt Orange",
    "#CC5500",
    "Orange"
  ],
  [
    "colour",
    "Terracotta",
    "#E2725B",
    "Orange"
  ],
  [
    "colour",
    "Apricot",
    "#FBCEB1",
    "Orange"
  ],
  [
    "colour",
    "Yellow",
    "#FFFF00",
    "Yellow & Gold"
  ],
  [
    "colour",
    "Lemon Yellow",
    "#FFF44F",
    "Yellow & Gold"
  ],
  [
    "colour",
    "Mustard",
    "#D4A017",
    "Yellow & Gold"
  ],
  [
    "colour",
    "Turmeric",
    "#E5B80B",
    "Yellow & Gold"
  ],
  [
    "colour",
    "Golden Yellow",
    "#FFDF00",
    "Yellow & Gold"
  ],
  [
    "colour",
    "Gold",
    "#D4AF37",
    "Yellow & Gold"
  ],
  [
    "colour",
    "Antique Gold",
    "#B08D57",
    "Yellow & Gold"
  ],
  [
    "colour",
    "Pastel Yellow",
    "#FDFD96",
    "Yellow & Gold"
  ],
  [
    "colour",
    "Green",
    "#008000",
    "Green"
  ],
  [
    "colour",
    "Dark Green",
    "#006400",
    "Green"
  ],
  [
    "colour",
    "Bottle Green",
    "#006A4E",
    "Green"
  ],
  [
    "colour",
    "Emerald Green",
    "#046307",
    "Green"
  ],
  [
    "colour",
    "Parrot Green",
    "#70B043",
    "Green"
  ],
  [
    "colour",
    "Leaf Green",
    "#4F7942",
    "Green"
  ],
  [
    "colour",
    "Olive Green",
    "#808000",
    "Green"
  ],
  [
    "colour",
    "Mehendi Green",
    "#827839",
    "Green"
  ],
  [
    "colour",
    "Mint Green",
    "#98FF98",
    "Green"
  ],
  [
    "colour",
    "Pista Green",
    "#93C572",
    "Green"
  ],
  [
    "colour",
    "Sage Green",
    "#9CAF88",
    "Green"
  ],
  [
    "colour",
    "Sea Green",
    "#2E8B57",
    "Green"
  ],
  [
    "colour",
    "Lime Green",
    "#32CD32",
    "Green"
  ],
  [
    "colour",
    "Forest Green",
    "#228B22",
    "Green"
  ],
  [
    "colour",
    "Blue",
    "#0000FF",
    "Blue"
  ],
  [
    "colour",
    "Navy Blue",
    "#000080",
    "Blue"
  ],
  [
    "colour",
    "Royal Blue",
    "#4169E1",
    "Blue"
  ],
  [
    "colour",
    "Sky Blue",
    "#87CEEB",
    "Blue"
  ],
  [
    "colour",
    "Baby Blue",
    "#89CFF0",
    "Blue"
  ],
  [
    "colour",
    "Powder Blue",
    "#B0E0E6",
    "Blue"
  ],
  [
    "colour",
    "Steel Blue",
    "#4682B4",
    "Blue"
  ],
  [
    "colour",
    "Peacock Blue",
    "#006D77",
    "Blue"
  ],
  [
    "colour",
    "Turquoise",
    "#40E0D0",
    "Blue"
  ],
  [
    "colour",
    "Teal",
    "#008080",
    "Blue"
  ],
  [
    "colour",
    "Cyan",
    "#00FFFF",
    "Blue"
  ],
  [
    "colour",
    "Indigo",
    "#4B0082",
    "Blue"
  ],
  [
    "colour",
    "Petrol Blue",
    "#005F6A",
    "Blue"
  ],
  [
    "colour",
    "Denim Blue",
    "#1560BD",
    "Blue"
  ],
  [
    "colour",
    "Purple",
    "#800080",
    "Purple"
  ],
  [
    "colour",
    "Violet",
    "#8F00FF",
    "Purple"
  ],
  [
    "colour",
    "Lavender",
    "#B57EDC",
    "Purple"
  ],
  [
    "colour",
    "Lilac",
    "#C8A2C8",
    "Purple"
  ],
  [
    "colour",
    "Mauve",
    "#B784A8",
    "Purple"
  ],
  [
    "colour",
    "Plum",
    "#8E4585",
    "Purple"
  ],
  [
    "colour",
    "Eggplant",
    "#614051",
    "Purple"
  ],
  [
    "colour",
    "Orchid",
    "#DA70D6",
    "Purple"
  ],
  [
    "colour",
    "Brown",
    "#964B00",
    "Brown"
  ],
  [
    "colour",
    "Chocolate",
    "#7B3F00",
    "Brown"
  ],
  [
    "colour",
    "Coffee",
    "#6F4E37",
    "Brown"
  ],
  [
    "colour",
    "Tan",
    "#D2B48C",
    "Brown"
  ],
  [
    "colour",
    "Camel",
    "#C19A6B",
    "Brown"
  ],
  [
    "colour",
    "Caramel",
    "#AF6E4D",
    "Brown"
  ],
  [
    "colour",
    "Copper",
    "#B87333",
    "Brown"
  ],
  [
    "colour",
    "Bronze",
    "#CD7F32",
    "Brown"
  ],
  [
    "colour",
    "Mocha",
    "#967969",
    "Brown"
  ],
  [
    "colour",
    "Multicolour",
    "",
    "Special colours"
  ],
  [
    "colour",
    "Dual Tone",
    "",
    "Special colours"
  ],
  [
    "colour",
    "Shaded / Ombre",
    "",
    "Special colours"
  ]
]

def seed(apps, schema_editor):
    Master = apps.get_model("catalog","Master")
    records = Master.objects.using(schema_editor.connection.alias)
    for kind,name,code,description in ROWS:
        if records.filter(kind=kind,name__iexact=name).exists():
            continue
        if code and records.filter(kind=kind,code__iexact=code).exists():
            code = ""
        records.create(kind=kind,name=name,code=code,description=description,active=True)

class Migration(migrations.Migration):
    dependencies=[("catalog","0009_audit_event")]
    operations=[migrations.RunPython(seed,migrations.RunPython.noop)]
