// Renders a simulated European license plate: blue band with the EU ring of
// stars and the country code, plus the plate number. Used both as a live input
// (registration form) and as a static display (vehicle list).

const SVG_NS = "http://www.w3.org/2000/svg";
const EU_STAR_COUNT = 12;

function buildEuStars() {
  const size = 40;
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("viewBox", `0 0 ${size} ${size}`);
  svg.setAttribute("class", "plate-stars");

  const cx = size / 2;
  const cy = size / 2;
  const radius = size * 0.36;

  for (let i = 0; i < EU_STAR_COUNT; i += 1) {
    const angle = (Math.PI * 2 * i) / EU_STAR_COUNT - Math.PI / 2;
    const star = document.createElementNS(SVG_NS, "text");
    star.setAttribute("x", (cx + radius * Math.cos(angle)).toFixed(2));
    star.setAttribute("y", (cy + radius * Math.sin(angle)).toFixed(2));
    star.setAttribute("text-anchor", "middle");
    star.setAttribute("dominant-baseline", "central");
    star.setAttribute("class", "plate-star");
    star.textContent = "★";
    svg.appendChild(star);
  }
  return svg;
}

function buildBand(codeText) {
  const code = el("div", { className: "plate-country-code", text: codeText });
  return { band: el("div", { className: "plate-band" }, [buildEuStars(), code]), code };
}

// Static, read-only plate (e.g. a row in the vehicle table).
function renderPlateStatic(countryCode, plateText, mini = false) {
  const { band } = buildBand(countryCode);
  const number = el("div", { className: "plate-number", text: plateText });
  return el("div", { className: `eu-plate${mini ? " mini" : ""}` }, [band, number]);
}

// Editable plate used as an input field. Returns handles so the caller can
// read the plate text and change the country code shown on the band.
function createPlateInput(initialCode) {
  const { band, code } = buildBand(initialCode);
  code.textContent = initialCode;

  const input = el("input", {
    className: "plate-input",
    attrs: { type: "text", placeholder: "ABC·123", maxlength: "12", autocomplete: "off", spellcheck: "false" },
  });
  input.addEventListener("input", () => {
    const start = input.selectionStart;
    input.value = input.value.toUpperCase();
    input.setSelectionRange(start, start);
  });

  const plate = el("div", { className: "eu-plate eu-plate-editable" }, [band, input]);
  // Clicking anywhere on the plate focuses the number field.
  plate.addEventListener("click", () => input.focus());

  return {
    element: plate,
    getPlate: () => input.value.trim(),
    setCountry: (newCode) => {
      code.textContent = newCode;
    },
    focus: () => input.focus(),
    setPlate: (text) => {
      input.value = text;
    },
    reset: () => {
      input.value = "";
    },
  };
}
