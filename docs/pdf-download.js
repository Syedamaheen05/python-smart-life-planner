"use strict";

async function downloadPdf(entry) {
  if (!window.PDFLib) throw new Error("The PDF library could not be loaded.");
  const { PDFDocument, StandardFonts, rgb } = window.PDFLib;
  const documentPdf = await PDFDocument.create();
  const regular = await documentPdf.embedFont(StandardFonts.Helvetica);
  const bold = await documentPdf.embedFont(StandardFonts.HelveticaBold);
  const green = rgb(0.02, 0.26, 0.13);
  const ink = rgb(0.10, 0.17, 0.13);
  const tint = rgb(0.91, 0.96, 0.93);
  const width = 595.28;
  const height = 841.89;
  const left = 48;
  const contentWidth = width - 2 * left;
  let page;
  let y;

  // Standard Helvetica uses WinAnsi. Preserve supported characters and render
  // non-encodable text visibly instead of failing an entire report.
  function printable(text, font) {
    return Array.from(String(text).normalize("NFC"), char => {
      try { font.encodeText(char); return char; }
      catch { return /\s/u.test(char) ? " " : "?"; }
    }).join("");
  }

  function wrap(text, maxWidth, size, font) {
    const lines = [];
    let line = "";
    for (const word of printable(text, font).split(/\s+/)) {
      const joined = line ? line + " " + word : word;
      if (font.widthOfTextAtSize(joined, size) <= maxWidth) {
        line = joined;
        continue;
      }
      if (line) lines.push(line);
      line = "";
      for (const char of word) {
        if (font.widthOfTextAtSize(line + char, size) > maxWidth) {
          lines.push(line);
          line = "";
        }
        line += char;
      }
    }
    return [...lines, line];
  }

  function draw(text, x, baseline, size, font = regular, color = ink) {
    page.drawText(printable(text, font), { x, y: baseline, size, font, color });
  }

  function newPage() {
    page = documentPdf.addPage([width, height]);
    const pageNumber = documentPdf.getPageCount();
    const developer = DATA.developer;
    const footer = `Developer: ${developer.developer_name} | GitHub: ${developer.github_username} | Email: ${developer.email}`;
    page.drawLine({ start: { x: left, y: 54 }, end: { x: width - left, y: 54 },
      thickness: 0.6, color: green });
    wrap(footer, contentWidth - 54, 8, regular).forEach((line, index) => draw(line, left, 40 - index * 10, 8));
    draw(`Page ${pageNumber}`, width - left - 42, 40, 8);
    draw("Smart Life Planner", left, height - 54, 23, bold, green);
    draw(entry.title, left, height - 79, 16, bold);
    draw(`Report ID: ${entry.id}    |    Generated: ${entry.date}`, left, height - 99, 9);
    y = height - 123;
  }

  function ensureSpace(required) {
    if (y - required < 66) {
      newPage();
      return true;
    }
    return false;
  }

  function heading(text) {
    draw(text, left, y - 14, 13, bold, green);
    y -= 24;
  }

  function drawTable(section) {
    const widths = section.headers.length === 2 ? [contentWidth * .57, contentWidth * .43]
      : [contentWidth * .40, contentWidth * .20, contentWidth * .20, contentWidth * .20];
    function layout(cells, header) {
      const font = header ? bold : regular;
      const lines = cells.map((cell, index) => wrap(cell, widths[index] - 14, 10, font));
      return { font, lines, height: Math.max(...lines.map(cell => cell.length)) * 13 + 5 };
    }
    function row(model, header, stripe) {
      if (header || stripe) page.drawRectangle({
        x: left, y: y - model.height, width: contentWidth, height: model.height, color: header ? green : tint
      });
      let x = left;
      model.lines.forEach((lines, column) => {
        lines.forEach((line, index) => draw(line, x + 7, y - 12 - index * 13, 10, model.font,
          header ? rgb(1, 1, 1) : ink));
        x += widths[column];
      });
      y -= model.height;
    }

    const header = layout(section.headers, true);
    const rows = section.rows.map(cells => layout(cells, false));
    ensureSpace(24 + header.height + (rows[0]?.height ?? 0));
    heading(section.heading);
    row(header, true, false);
    rows.forEach((model, index) => {
      if (ensureSpace(model.height)) {
        heading(section.heading + " (continued)");
        row(header, true, false);
      }
      row(model, false, index % 2 === 0);
    });
    y -= 10;
  }

  function drawText(section) {
    const blocks = section.blocks.map(block => {
      const headingLines = block.title ? wrap(block.title, contentWidth, 10, bold) : [];
      const lines = block.items.flatMap(item => wrap(item, contentWidth - 12, 10, regular));
      return { headingLines, lines, height: (headingLines.length + lines.length) * 14 + 6 };
    });
    ensureSpace(24 + (blocks[0]?.height ?? 0));
    heading(section.heading);
    for (const block of blocks) {
      if (ensureSpace(block.height)) heading(section.heading + " (continued)");
      for (const line of block.headingLines) {
        draw(line, left, y - 10, 10, bold);
        y -= 14;
      }
      for (const line of block.lines) {
        draw(line, left + 12, y - 10, 10);
        y -= 14;
      }
      y -= 6;
    }
    y -= 8;
  }

  documentPdf.setTitle(entry.title);
  documentPdf.setAuthor(DATA.developer.developer_name);
  newPage();
  for (const section of entry.sections) {
    if (section.headers) drawTable(section);
    else drawText(section);
  }
  const bytes = await documentPdf.save();
  const url = URL.createObjectURL(new Blob([bytes], { type: "application/pdf" }));
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = entry.filename;
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 15000);
}
