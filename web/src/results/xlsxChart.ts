import type { AxisFormat } from "./chartSource";
import { column, invalidXml, xml } from "./xlsx";

export interface WorkbookChart {
  dataSheet: number;
  title: string;
  x: AxisFormat;
  y: AxisFormat;
  right?: AxisFormat;
  series: { x: number; y: number; right?: boolean }[];
  points?: boolean;
  grid?: boolean;
  legend?: boolean;
}

const chartNs = "http://schemas.openxmlformats.org/drawingml/2006/chart";
const mainNs = "http://schemas.openxmlformats.org/drawingml/2006/main";
const relNs = "http://schemas.openxmlformats.org/officeDocument/2006/relationships";
const str = (value: string) => xml(value.replace(invalidXml, ""));
// The series colours of the app; Excel would otherwise give every point its own.
const colours = ["2A78D6", "EB6834", "1BAF7A", "EDA100", "E87BA4", "008300", "6250D6", "E34948"];
const fill = (colour: string) => `<a:solidFill><a:srgbClr val="${colour}"/></a:solidFill>`;
const line = (colour: string, width: number) => `<a:ln w="${width}">${fill(colour)}</a:ln>`;
const text = (value: string, size: number) => `<c:title><c:tx><c:rich><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr sz="${size}" b="0"/><a:t xml:space="preserve">${str(value)}</a:t></a:r></a:p></c:rich></c:tx><c:overlay val="0"/></c:title>`;

function valueAxis(format: AxisFormat, id: number, cross: number, position: "b" | "l" | "r", grid: boolean, hidden = false) {
  return `<c:valAx><c:axId val="${id}"/><c:scaling>${format.log ? '<c:logBase val="10"/>' : ""}<c:orientation val="minMax"/>${
    format.max === undefined ? "" : `<c:max val="${format.max}"/>`}${
    format.min === undefined ? "" : `<c:min val="${format.min}"/>`}</c:scaling><c:delete val="${hidden ? 1 : 0}"/><c:axPos val="${position}"/>${
    grid ? `<c:majorGridlines><c:spPr>${line("E6E1D8", 9525)}</c:spPr></c:majorGridlines>` : ""}${format.title && !hidden ? text(format.title, 1000) : ""}<c:numFmt formatCode="General" sourceLinked="0"/><c:majorTickMark val="out"/><c:minorTickMark val="none"/><c:tickLblPos val="low"/><c:crossAx val="${cross}"/><c:crosses val="${position === "r" ? "max" : "min"}"/><c:crossBetween val="midCat"/></c:valAx>`;
}

export function scatterChart(chart: WorkbookChart, sheetName: string, rows: number) {
  const { title, x, y, right, series, points, grid, legend } = chart;
  const sheet = "'" + sheetName.replaceAll("'", "''") + "'!";
  const ref = (index: number, start: number, end?: number) => {
    const col = "$" + column(index);
    return str(`${sheet}${col}$${start}${end === undefined ? "" : `:${col}$${end}`}`);
  };
  const group = (secondary: boolean, xId: number, yId: number) =>
    `<c:scatterChart><c:scatterStyle val="${points ? "marker" : "lineMarker"}"/><c:varyColors val="0"/>${
      series.map((s, index) => !!s.right === secondary ? `<c:ser><c:idx val="${index}"/><c:order val="${index}"/><c:tx><c:strRef><c:f>${ref(s.y, 1)}</c:f></c:strRef></c:tx>${
        points ? "<c:spPr><a:ln><a:noFill/></a:ln></c:spPr>" : `<c:spPr>${line(colours[index % 8], 19050)}</c:spPr>`}<c:marker><c:symbol val="${["circle", "square", "diamond", "triangle", "x", "plus", "star", "dash"][index % 8]}"/><c:size val="4"/><c:spPr>${fill(colours[index % 8])}${line(colours[index % 8], 9525)}</c:spPr></c:marker>
        <c:xVal><c:numRef><c:f>${ref(s.x, 2, rows + 1)}</c:f></c:numRef></c:xVal><c:yVal><c:numRef><c:f>${ref(s.y, 2, rows + 1)}</c:f></c:numRef></c:yVal><c:smooth val="0"/></c:ser>` : "").join("")}
      <c:axId val="${xId}"/><c:axId val="${yId}"/></c:scatterChart>`;
  return `<c:chartSpace xmlns:c="${chartNs}" xmlns:a="${mainNs}"><c:chart>${text(title, 1300)}<c:autoTitleDeleted val="0"/><c:plotArea><c:layout/>${group(false, 10, 20)}${
    right ? group(true, 30, 40) : ""}${valueAxis(x, 10, 20, "b", false)}${valueAxis(y, 20, 10, "l", grid !== false)}${
    right ? valueAxis(x, 30, 40, "b", false, true) + valueAxis(right, 40, 30, "r", false) : ""}</c:plotArea>${
    legend === false ? "" : '<c:legend><c:legendPos val="b"/><c:overlay val="0"/></c:legend>'}<c:plotVisOnly val="1"/><c:dispBlanksAs val="gap"/></c:chart></c:chartSpace>`;
}

export function drawing() {
  return `<xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing" xmlns:a="${mainNs}" xmlns:c="${chartNs}" xmlns:r="${relNs}">
    <xdr:oneCellAnchor><xdr:from><xdr:col>0</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>8</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:from>
    <xdr:ext cx="6858000" cy="4191000"/><xdr:graphicFrame macro=""><xdr:nvGraphicFramePr><xdr:cNvPr id="2" name="Chart"/><xdr:cNvGraphicFramePr/></xdr:nvGraphicFramePr>
    <xdr:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/></xdr:xfrm><a:graphic><a:graphicData uri="${chartNs}"><c:chart r:id="rId1"/></a:graphicData></a:graphic>
    </xdr:graphicFrame><xdr:clientData/></xdr:oneCellAnchor></xdr:wsDr>`;
}
