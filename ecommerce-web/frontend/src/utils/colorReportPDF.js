import { jsPDF } from "jspdf";

export async function generateColorReport(result, categoryNames = {}) {

  if (!result?.analysis || !result?.palettes) {
    throw new Error("Color analysis is unavailable.");
  }

  const doc = new jsPDF({
    orientation: "portrait",
    unit: "mm",
    format: "a4",
    compress: true
  });

  const analysis = result.analysis;
  const appearance = analysis.appearance || {};
  const profile = result.personal_profile || {};
  const statistics = result.statistics || {};

  const GREEN = "#123D34";
  const GOLD = "#A47B42";
  const CREAM = "#FCFAF5";
  const WHITE = "#FFFFFF";
  const DARK = "#243D35";
  const MUTED = "#596B65";
  const LIGHT = "#EFECE3";

  let y = 0;

  const list = value =>
    Array.isArray(value) ? value.filter(Boolean) : [];

  function clean(value) {
    return String(value ?? "")
      .replace(/[^\x20-\x7E]/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  }

  function text(value, x, top, size = 10,
                color = DARK, bold = false, width = 180) {

    doc.setFont("helvetica", bold ? "bold" : "normal");
    doc.setFontSize(size);
    doc.setTextColor(color);

    let s = clean(value) || "-";

    if (doc.getTextWidth(s) > width) {
      while (s.length && doc.getTextWidth(s + "...") > width) {
        s = s.slice(0, -1);
      }
      s += "...";
    }

    doc.text(s, x, top);
  }

  function box(x, top, w, h, color) {
    doc.setFillColor(color);
    doc.rect(x, top, w, h, "F");
  }

  function swatch(x, top, w, h, hex) {
    if (!/^#[0-9a-f]{6}$/i.test(hex)) return;

    doc.setFillColor(hex);
    doc.setDrawColor("#D7D4CB");
    doc.setLineWidth(0.2);
    doc.roundedRect(x, top, w, h, 2, 2, "FD");
  }

  function page() {
    box(0, 0, 210, 297, CREAM);
    box(0, 0, 210, 27, GREEN);

    text("NEXAMART", 15, 17, 19, WHITE, true);
    text("AI PERSONAL COLOR STUDIO", 131, 16, 9, "#E5C89A", true, 65);

    box(15, 32, 180, 0.4, GOLD);

    y = 43;
  }

  function newPage() {
    doc.addPage();
    page();
  }

  function space(height) {
    if (y + height > 272) {
      newPage();
      return true;
    }
    return false;
  }

  function heading(title) {
    space(30);
    text(title, 15, y, 18, GREEN, true);
    y += 5;
    box(15, y, 28, 0.7, GOLD);
    y += 10;
  }

  function paragraph(value) {

    if (!clean(value)) return;

    doc.setFont("helvetica", "normal");
    doc.setFontSize(10);

    const lines = doc.splitTextToSize(clean(value), 176);

    for (const line of lines) {
      space(7);
      text(line, 15, y, 10, MUTED);
      y += 5.5;
    }

    y += 4;
  }

  // COVER PAGE

  box(0, 0, 210, 297, GREEN);

  box(15, 16, 180, 0.5, GOLD);
  box(15, 267, 180, 0.5, GOLD);

  text("NEXAMART", 15, 34, 25, WHITE, true);
  text("PERSONAL COLOR STUDIO", 15, 45, 11, "#E8C99A", true);

  doc.setFont("times", "normal");
  doc.setTextColor(WHITE);
  doc.setFontSize(39);
  doc.text("Your Personal", 15, 90);
  doc.text("Color Report", 15, 107);

  text(
    "PERSONALIZED FASHION AND STYLE ANALYSIS",
    15, 123, 10, "#E8C99A", true
  );

  text(
    profile.suggested_season || "Personal Palette",
    15, 151, 25, WHITE, true
  );

  text(
    "Your suggested seasonal color profile",
    15, 162, 11, "#D6E4DB"
  );

  const signature = list(result.palettes.signature_colors);

  const coverColors = signature.length
    ? signature
    : Object.values(result.palettes).flat().filter(Boolean);

  coverColors.slice(0, 6).forEach((color, i) => {
    swatch(15 + i * 30, 181, 26, 35, color.hex);
  });

  text(
    "Prepared especially for your personal style journey.",
    15, 237, 11, WHITE
  );

  text(
    new Date().toLocaleDateString("en-GB"),
    15, 252, 10, "#E8C99A"
  );

  text("NEXAMART FASHION", 15, 279, 10, WHITE, true);

  // PERSONAL PROFILE

  newPage();

  heading("Your Style Profile");

  const details = [
    ["Estimated Skin Tone", analysis.estimated_skin_tone],
    ["Sampled Skin Color", analysis.sampled_color],
    ["Facial Contrast", appearance.contrast_level],
    ["Visible Iris Color", appearance.visible_iris_color?.hex],
    ["Suggested Season", profile.suggested_season],
    ["Undertone", analysis.undertone || "Uncertain"]
  ];

  details.forEach(([label, value]) => {

    box(15, y - 5, 180, 14, LIGHT);

    text(label, 20, y + 3, 10, MUTED, true, 77);
    text(value || "Unavailable", 100, y + 3, 11, GREEN, true, 69);

    if (/^#[0-9a-f]{6}$/i.test(value)) {
      swatch(174, y - 2, 13, 8, value);
    }

    y += 17;
  });

  y += 5;

  heading("Your Color Collection");

  const stats = [
    ["Colors", statistics.personalized_colors],
    ["Categories", statistics.palette_categories],
    ["Outfits", statistics.outfit_combinations],
    ["Products", statistics.matched_products]
  ];

  stats.forEach(([label, value], index) => {

    const x = 15 + index * 46;

    box(x, y, 42, 25, GREEN);

    text(value ?? "-", x + 5, y + 11, 16, WHITE, true, 32);
    text(label, x + 5, y + 19, 9, "#E8C99A", false, 34);
  });

  y += 36;

  if (profile.alternative_seasons?.length) {
    paragraph(
      "Alternative seasonal palettes: " +
      profile.alternative_seasons.map(item => item.name).join(" / ")
    );
  }

  paragraph(
    "These recommendations are photo-based styling suggestions. Lighting, camera settings and cosmetics can influence the results. A single photograph cannot reliably establish natural undertone."
  );

  list(analysis.image_quality?.warnings).forEach(paragraph);

  // ALL PERSONALIZED PALETTES

  newPage();

  heading("Your Color Palettes");

  paragraph(
    "Explore your personalized clothing colors. Each shade includes its HEX code for convenient color matching."
  );

  for (const [key, colors] of Object.entries(result.palettes)) {

    if (!Array.isArray(colors) || !colors.length) continue;

    const name = categoryNames[key] || key.replaceAll("_", " ");

    space(50);

    text(name, 15, y, 14, GREEN, true);

    y += 8;

    for (let i = 0; i < colors.length; i += 4) {

      if (space(35)) {
        text(name + " (continued)", 15, y, 13, GREEN, true);
        y += 8;
      }

      colors.slice(i, i + 4).forEach((color, index) => {

        const x = 15 + index * 46;

        swatch(x, y, 41, 17, color.hex);

        text(color.name, x, y + 23, 9, DARK, true, 41);
        text(color.hex, x, y + 29, 8, MUTED, false, 41);
      });

      y += 35;
    }

    y += 5;
  }

  // OUTFIT LOOKBOOK

  if (result.outfits?.length) {

    newPage();

    heading("Your Outfit Lookbook");

    paragraph(
      "Discover coordinated clothing combinations for different occasions."
    );

    for (const outfit of result.outfits) {

      space(65);

      box(15, y - 5, 180, 13, GREEN);

      text(outfit.name, 20, y + 3, 12, WHITE, true, 168);

      y += 16;

      paragraph(outfit.occasion);

      const items = list(outfit.items);

      for (let i = 0; i < items.length; i += 4) {

        space(32);

        items.slice(i, i + 4).forEach((item, index) => {

          const x = 15 + index * 46;

          swatch(x, y, 41, 14, item.hex);

          text(item.role, x, y + 20, 9, GOLD, true, 41);
          text(item.color_name, x, y + 26, 9, DARK, false, 41);
        });

        y += 32;
      }

      paragraph(outfit.styling_tip);

      y += 6;
    }
  }

  // MATCHING PRODUCTS

  newPage();

  heading("Selected For You");

  paragraph(
    "Personalized clothing recommendations from the NexaMart fashion collection."
  );

  if (!result.products?.length) {
    paragraph("No matching products were available during this analysis.");
  }

  for (const product of list(result.products)) {

    space(36);

    box(15, y - 5, 180, 31, LIGHT);

    swatch(20, y, 19, 19, product.product_hex);

    text(product.name, 44, y + 3, 11, GREEN, true, 105);

    text(
      "Color: " + (product.product_color || "-"),
      44, y + 10, 9, MUTED, false, 100
    );

    text(
      "Suggested: " + (product.recommended_color || "-"),
      44, y + 17, 9, MUTED, false, 100
    );

    text(
      "PKR " + Number(product.price).toLocaleString("en-PK"),
      150, y + 7, 10, GREEN, true, 42
    );

    if (product.variant_stock != null) {
      text(
        "Stock: " + product.variant_stock,
        150, y + 16, 9, GOLD, false, 42
      );
    }

    y += 36;
  }

  paragraph(
    "Prices and stock reflect the analysis result and may change. Please confirm availability before purchasing."
  );

  // FOOTER

  const total = doc.getNumberOfPages();

  for (let i = 2; i <= total; i++) {

    doc.setPage(i);

    box(15, 279, 180, 0.4, GOLD);

    text(
      "NEXAMART | PERSONAL COLOR STUDIO",
      15, 287, 8, GREEN, true
    );

    text(
      "Page " + i + " / " + total,
      169, 287, 8, MUTED, false, 27
    );
  }

  doc.setProperties({
    title: "NexaMart Personal Color Report",
    author: "NexaMart",
    subject: "Personalized Fashion Recommendations"
  });

  await doc.save(
    "NexaMart-Personal-Color-Report.pdf",
    { returnPromise: true }
  );
}
