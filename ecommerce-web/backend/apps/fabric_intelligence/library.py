def fabric(
    name,
    description,
    seasons,
    occasions,
    breathability,
    warmth,
    texture,
    care,
    temperature,
):
    return {
        "name": name,
        "description": description,
        "seasons": seasons,
        "occasions": occasions,
        "breathability": breathability,
        "warmth": warmth,
        "texture": texture,
        "care_guidance": care,
        "temperature_preference": temperature,
    }


FABRICS = [

    fabric(
        "Cotton",
        "A versatile natural fiber commonly used in everyday clothing.",
        ["SUMMER", "ALL_SEASON"],
        ["Everyday", "Office", "University", "Travel"],
        "Generally high",
        "Light to medium",
        "Soft and comfortable",
        "Check for shrinkage and follow the garment washing label.",
        ["MILD", "WARM", "HOT"],
    ),

    fabric(
        "Lawn",
        "A fine, lightweight fabric popular in Pakistani summer clothing.",
        ["SUMMER"],
        ["Everyday", "University", "Eid", "Casual"],
        "Generally high",
        "Light",
        "Fine and smooth",
        "Protect printed colors and delicate embroidery during washing.",
        ["WARM", "HOT"],
    ),

    fabric(
        "Linen",
        "A natural flax fabric with a relaxed, textured appearance.",
        ["SUMMER"],
        ["Office", "Travel", "Everyday", "Casual"],
        "Generally high",
        "Light",
        "Crisp and textured",
        "Follow the care label and expect natural creasing.",
        ["WARM", "HOT"],
    ),

    fabric(
        "Silk",
        "A smooth textile valued for its natural sheen and elegant drape.",
        ["ALL_SEASON"],
        ["Wedding", "Dinner", "Formal Events", "Eid"],
        "Depends on weave",
        "Light to medium",
        "Smooth and luxurious",
        "Check whether professional cleaning is required.",
        ["MILD", "WARM"],
    ),

    fabric(
        "Chiffon",
        "A lightweight, sheer fabric often used in layered formal outfits.",
        ["SUMMER", "ALL_SEASON"],
        ["Wedding", "Party", "Dinner", "Eid"],
        "Depends on fiber and lining",
        "Light",
        "Sheer and flowing",
        "Protect against snagging and follow the care label.",
        ["MILD", "WARM"],
    ),

    fabric(
        "Khaddar",
        "A textured woven fabric popular in traditional winter clothing.",
        ["WINTER"],
        ["Everyday", "University", "Office"],
        "Depends on weave",
        "Medium to warm",
        "Textured and substantial",
        "Check shrinkage instructions before washing.",
        ["COLD", "COOL"],
    ),

    fabric(
        "Karandi",
        "A textured fabric commonly used for Pakistani winter collections.",
        ["WINTER"],
        ["Everyday", "Office", "Dinner"],
        "Depends on blend",
        "Medium to warm",
        "Textured",
        "Confirm fiber composition and follow garment instructions.",
        ["COLD", "COOL"],
    ),

    fabric(
        "Velvet",
        "A rich pile fabric commonly used for luxury and festive wear.",
        ["WINTER"],
        ["Wedding", "Dinner", "Party", "Formal Events"],
        "Generally low",
        "Warm",
        "Plush and rich",
        "Avoid crushing the pile or applying direct ironing pressure.",
        ["COLD", "COOL"],
    ),

    fabric(
        "Wool",
        "An insulating natural fiber commonly used for winter garments.",
        ["WINTER"],
        ["Office", "Travel", "Everyday"],
        "Depends on construction",
        "Warm",
        "Soft to textured",
        "Check for wool-specific washing and drying requirements.",
        ["COLD", "COOL"],
    ),

    fabric(
        "Denim",
        "A structured twill fabric commonly used for casual clothing.",
        ["ALL_SEASON"],
        ["Everyday", "Travel", "University", "Casual"],
        "Depends on weight",
        "Medium",
        "Firm and structured",
        "Follow washing instructions to protect the dye and finish.",
        ["COOL", "MILD"],
    ),

    fabric(
        "Organza",
        "A sheer, structured fabric used in decorative formal clothing.",
        ["ALL_SEASON"],
        ["Wedding", "Party", "Eid"],
        "Depends on composition",
        "Light",
        "Crisp and sheer",
        "Protect delicate threads and embellishments.",
        ["MILD", "WARM"],
    ),

    fabric(
        "Georgette",
        "A flowing fabric with a lightly textured surface.",
        ["ALL_SEASON"],
        ["Dinner", "Wedding", "Office", "Party"],
        "Depends on fiber",
        "Light",
        "Flowing and textured",
        "Avoid rough handling and check heat restrictions.",
        ["MILD", "WARM"],
    ),

    fabric(
        "Satin",
        "A smooth weave with a glossy face and elegant appearance.",
        ["ALL_SEASON"],
        ["Dinner", "Wedding", "Party"],
        "Depends on fiber",
        "Light to medium",
        "Smooth and glossy",
        "Check fiber composition before washing or ironing.",
        ["MILD", "WARM"],
    ),

    fabric(
        "Cambric",
        "A fine woven fabric commonly used for everyday clothing.",
        ["SUMMER", "ALL_SEASON"],
        ["Everyday", "Office", "University"],
        "Generally high for lightweight cotton",
        "Light to medium",
        "Smooth and crisp",
        "Follow the label to protect printed designs.",
        ["MILD", "WARM", "HOT"],
    ),

    fabric(
        "Jacquard",
        "A patterned woven textile often used for decorative clothing.",
        ["ALL_SEASON"],
        ["Wedding", "Eid", "Dinner", "Formal Events"],
        "Depends on weave",
        "Variable",
        "Patterned and textured",
        "Protect raised patterns and decorative threads.",
        ["COOL", "MILD"],
    ),

    fabric(
        "Jersey",
        "A knitted fabric commonly used in flexible everyday garments.",
        ["ALL_SEASON"],
        ["Everyday", "Sports", "Travel"],
        "Depends on composition",
        "Variable",
        "Soft and stretchy",
        "Avoid stretching wet garments and follow the care label.",
        ["MILD", "WARM"],
    ),

    fabric(
        "Rayon",
        "A regenerated cellulose fiber commonly used for flowing outfits.",
        ["SUMMER"],
        ["Everyday", "Office", "University"],
        "Often breathable",
        "Light",
        "Soft and flowing",
        "Check washing instructions because some rayon weakens when wet.",
        ["WARM", "HOT"],
    ),

    fabric(
        "Polyester",
        "A synthetic fiber used in many clothing and sportswear blends.",
        ["ALL_SEASON"],
        ["Sports", "Travel", "Everyday"],
        "Depends on construction",
        "Variable",
        "Variable",
        "Check heat restrictions before ironing or drying.",
        ["COOL", "MILD", "WARM"],
    ),

    fabric(
        "Fleece",
        "A soft insulating fabric used for cold-weather clothing.",
        ["WINTER"],
        ["Everyday", "Sports", "Travel"],
        "Depends on construction",
        "Warm",
        "Soft and fuzzy",
        "Follow drying instructions and avoid excessive heat.",
        ["COLD", "COOL"],
    ),

    fabric(
        "Boski",
        "A traditional smooth fabric commonly associated with formal menswear.",
        ["ALL_SEASON"],
        ["Wedding", "Eid", "Dinner", "Formal Events"],
        "Depends on fiber and blend",
        "Light to medium",
        "Smooth and lustrous",
        "Confirm the actual fiber composition before cleaning.",
        ["MILD", "WARM"],
    ),
]


FABRIC_INDEX = {
    item["name"].casefold(): item
    for item in FABRICS
}


DISCLAIMER = (
    "General styling guidance based on typical fabric properties. "
    "Actual comfort depends on fiber composition, weight, weave, "
    "lining and humidity. Always follow the garment care label."
)
