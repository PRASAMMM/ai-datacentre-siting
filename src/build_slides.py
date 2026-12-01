"""Builds the BDA25701 artefact-demonstration deck on top of the Ravensbourne slide template."""
import copy
from pathlib import Path
from PIL import Image
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_THEME_COLOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / 'reports' / 'figures'
SHOTS = Path('/tmp/shots')
TEMPLATE = '/tmp/tpl/tpl.pptx'
OUT = ROOT / 'deliverables' / 'BDA25701_AI_Datacentre_Siting_Presentation.pptx'
OUT.parent.mkdir(exist_ok=True)

NAVY, BLUE, ORANGE, GREEN, GREY, RED = (MSO_THEME_COLOR.TEXT_2, MSO_THEME_COLOR.ACCENT_1, MSO_THEME_COLOR.ACCENT_2,
                                        MSO_THEME_COLOR.ACCENT_3, MSO_THEME_COLOR.ACCENT_4, MSO_THEME_COLOR.ACCENT_5)
LIGHT = MSO_THEME_COLOR.BACKGROUND_2
WHITE = MSO_THEME_COLOR.BACKGROUND_1
DARK = MSO_THEME_COLOR.TEXT_1

prs = Presentation(TEMPLATE)

# ---- 1. update the footer text on every layout ----------------------------------------------------------------------
for layout in prs.slide_layouts:
    for t in layout.element.iter('{http://schemas.openxmlformats.org/drawingml/2006/main}t'):
        if t.text and 'BDA25703' in t.text:
            t.text = 'BDA25701 Data Science Concepts  ·  Artefact Demonstration'

# ---- 2. remove the template's example slides ---------------------------------------------------------------------------
sldIdLst = prs.slides._sldIdLst
for sldId in list(sldIdLst):
    prs.part.drop_rel(sldId.rId)
    sldIdLst.remove(sldId)

# the template's notes master has no notes body placeholder; add one so speaker notes work
import re as _re
from lxml import etree as _et
_ns = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
from pptx.oxml import parse_xml as _px
_body = _px(f'''<p:sp {_ns}><p:nvSpPr><p:cNvPr id="90" name="Notes Placeholder"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="body" sz="quarter" idx="1"/></p:nvPr></p:nvSpPr><p:spPr><a:xfrm><a:off x="685800" y="4400550"/><a:ext cx="5486400" cy="3600450"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr><p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:endParaRPr lang="en-GB"/></a:p></p:txBody></p:sp>''')
_nm = prs.notes_master
if not any(ph_.placeholder_format.type is not None and ph_.placeholder_format.idx == 1 for ph_ in _nm.placeholders):
    _nm.shapes._spTree.append(_body)

L_TITLE, L_CONTENT, L_DEMO = prs.slide_layouts[1], prs.slide_layouts[2], prs.slide_layouts[3]


def ph(slide, idx):
    for p in slide.placeholders:
        if p.placeholder_format.idx == idx:
            return p
    raise KeyError(idx)


def remove_ph(slide, idx):
    p = ph(slide, idx)
    p.element.getparent().remove(p.element)


def set_text(shape, lines, size=None, bold_first=False):
    """lines: list of str or (str, dict). dict keys: bold, color, size, bullet, space."""
    tf = shape.text_frame
    tf.clear()
    first = True
    for item in lines:
        text, opt = (item, {}) if isinstance(item, str) else item
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        r = p.add_run()
        r.text = text
        f = r.font
        if opt.get('size', size):
            f.size = Pt(opt.get('size', size))
        if opt.get('bold'):
            f.bold = True
        if opt.get('color') is not None:
            f.color.theme_color = opt['color']
        if opt.get('space') is not None:
            p.space_before = Pt(opt['space'])
        if opt.get('align'):
            p.alignment = opt['align']
    return tf


def textbox(slide, x, y, w, h, lines, size=14, anchor=MSO_ANCHOR.TOP, name=None, margin=0):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for side in ('left', 'right', 'top', 'bottom'):
        setattr(tf, 'margin_' + side, Inches(margin))
    set_text(tb, lines, size)
    if name:
        tb.name = name
    return tb


def box(slide, x, y, w, h, fill=LIGHT, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE, name=None):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.theme_color = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.theme_color = line
        s.line.width = Pt(1)
    s.shadow.inherit = False
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = 0.08
    if name:
        s.name = name
    s.text_frame.text = ''
    return s


def stat(slide, x, y, w, h, big, small, colour=NAVY, big_size=30, name=None):
    box(slide, x, y, w, h, name=name)
    textbox(slide, x + 0.2, y + 0.12, w - 0.4, h - 0.24,
            [(big, {'size': big_size, 'bold': True, 'color': colour}), (small, {'size': 12, 'color': GREY, 'space': 2})],
            name=(name or 'stat') + ' text')


def picture(slide, path, x, y, w=None, h=None, name=None, border=False):
    im = Image.open(path)
    ratio = im.height / im.width
    if w is not None and h is not None:  # fit inside the box, keep aspect, centre
        if w * ratio > h:
            nw, nh = h / ratio, h
        else:
            nw, nh = w, w * ratio
        x, y, w, h = x + (w - nw) / 2, y + (h - nh) / 2, nw, nh
    elif w is not None:
        h = w * ratio
    else:
        w = h / ratio
    pic = slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        pic.name = name
    if border:
        pic.line.color.theme_color = MSO_THEME_COLOR.ACCENT_6
        pic.line.width = Pt(0.75)
    return pic


def table(slide, x, y, w, rows, col_w, size=12, highlight_row=None, name=None, row_h=0.36):
    shape = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(row_h * len(rows)))
    if name:
        shape.name = name
    t = shape.table
    tblPr = t._tbl.tblPr
    # remove the default table style banding look
    tblPr.set('bandRow', '0'); tblPr.set('firstRow', '0')
    for j, cw in enumerate(col_w):
        t.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        t.rows[i].height = Inches(row_h)
        for j, val in enumerate(row):
            c = t.cell(i, j)
            c.fill.solid()
            if i == 0:
                c.fill.fore_color.theme_color = NAVY
            elif highlight_row is not None and i == highlight_row:
                c.fill.fore_color.rgb = RGBColor(0xE3, 0xF1, 0xE8)
            else:
                c.fill.fore_color.theme_color = WHITE if i % 2 else LIGHT
            c.margin_left = c.margin_right = Inches(0.08)
            c.margin_top = c.margin_bottom = Inches(0.03)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = c.text_frame
            tf.text = str(val)
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.RIGHT
            f = p.runs[0].font
            f.size = Pt(size)
            if i == 0:
                f.bold = True
                f.color.theme_color = WHITE
            else:
                f.color.theme_color = DARK
                if highlight_row is not None and i == highlight_row:
                    f.bold = True
    return shape


def content_slide(title, subtitle, section=None):
    s = prs.slides.add_slide(L_CONTENT)
    ph(s, 100).text = title
    ph(s, 100).text_frame.paragraphs[0].runs[0].font.size = Pt(28)
    if subtitle:
        ph(s, 101).text = subtitle
    else:
        remove_ph(s, 101)
    return s


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text.strip()


def bullets(slide, idx, items, size=15):
    """Fill the body placeholder with a heading + bullet items."""
    body = ph(slide, idx)
    tf = body.text_frame
    tf.clear()
    first = True
    for item in items:
        text, opt = (item, {}) if isinstance(item, str) else item
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        if opt.get('head'):
            r = p.add_run(); r.text = text; r.font.bold = True; r.font.size = Pt(size); r.font.color.theme_color = NAVY
            p.space_before = Pt(opt.get('space', 10))
            continue
        pPr = p._p.get_or_add_pPr()
        pPr.set('marL', str(Emu(Inches(0.25)))); pPr.set('indent', str(-Emu(Inches(0.25))))
        for el in pPr.findall('{http://schemas.openxmlformats.org/drawingml/2006/main}buNone'):
            pPr.remove(el)
        bu = pPr.makeelement('{http://schemas.openxmlformats.org/drawingml/2006/main}buChar', {'char': '•'})
        pPr.append(bu)
        p.space_before = Pt(6)
        if isinstance(text, list):  # rich runs: [(text, bold)]
            for seg, b in text:
                r = p.add_run(); r.text = seg; r.font.size = Pt(size); r.font.bold = b
        else:
            r = p.add_run(); r.text = text; r.font.size = Pt(size)
    return body


# =====================================================================================================================
# Slide 1: title
s = prs.slides.add_slide(L_TITLE)
t = ph(s, 101); t.left, t.top, t.width, t.height = Inches(0.6), Inches(1.7), Inches(12.1), Inches(2.0)
set_text(t, [('Where should the next AI data centre go?', {'size': 38, 'bold': True}),
             ('Forecasting grid carbon intensity to site AI infrastructure', {'size': 22, 'color': GREY, 'space': 8})])
b = ph(s, 102); b.left, b.top, b.width, b.height = Inches(0.6), Inches(4.1), Inches(11.0), Inches(1.4)
set_text(ph(s, 102), ['[Your name]', '[Student ID]', 'BDA25701 Data Science Concepts', '3 December 2026'])
notes(s, """
(0:30) Good morning. My project asks a simple business question: if a company is about to build a large AI data centre, which country should it build in so the electricity it uses causes the least CO2 over the rest of this decade?
In the next 20 minutes you will see the business problem and the data, how I prepared and explored it, the machine-learning approach and how I tested it, two live demos (the Jupyter notebook and the decision website) and the insights for the business.
A recorded backup of both demos is ready in case anything fails.
Timing plan: 1 0:30 | 2 2:00 | 3 2:00 | 4 2:00 | 5 demo 4:30 | 6 2:00 | 7 demo 3:30 | 8 1:30 | 9 1:00 | 10 0:30 = 19:30.
""")

# Slide 2: business problem
s = content_slide('One siting decision can change a data centre’s CO₂ 40-fold',
                  'Business problem, decision-maker and KPIs')
bullets(s, 102, [
    ('The problem', {'head': True, 'space': 0}),
    'AI is driving a data-centre boom: global demand 415 TWh in 2024, 945 TWh by 2030 in the IEA Base case (IEA, 2025)',
    'A 100 MW AI campus uses about 841 GWh a year for 15–20 years; its CO₂ depends on the grid it plugs into',
    'Grids change quickly, so today’s carbon numbers are the wrong guide for 2026–2030',
    ('Decision-maker', {'head': True}),
    'A data-centre developer or investor choosing which country to shortlist for a new AI campus',
    ('Objectives', {'head': True}),
    'Forecast each country’s grid carbon intensity to 2030, group similar grids, and rank countries for siting',
], size=15)
ph(s, 102).width = Inches(7.0)
textbox(s, 8.0, 1.62, 4.8, 0.35, [('KPIs (targets set before modelling)', {'bold': True, 'color': NAVY, 'size': 15})])
stat(s, 8.0, 2.05, 4.8, 1.25, 'Beat “no change”', 'Forecast error (MAE) lower than assuming the grid stays the same', BLUE, 24, 'KPI 1')
stat(s, 8.0, 3.45, 4.8, 1.25, 'Rank ≥ 0.9', 'Spearman rank correlation, because siting is a ranking decision', BLUE, 24, 'KPI 2')
stat(s, 8.0, 4.85, 4.8, 1.25, 'kt CO₂ avoided', 'Emissions saved by the best site versus the median candidate', GREEN, 24, 'KPI 3')
notes(s, """
(2:00) Start with the business. AI workloads have pushed data-centre electricity demand to about 415 TWh in 2024, and the International Energy Agency's Base case more than doubles that to around 945 TWh by 2030.
The decision I support is made by a developer or investor: which country to shortlist for a new 100 MW AI campus. That campus uses around 841 GWh a year, for 15 to 20 years, so the location decision locks in its emissions.
The catch is that grids are changing fast. A country that looks dirty today might be clean by 2030, and the reverse. So the decision needs a forecast, not today's numbers.
I set three KPIs before modelling: beat the no-change forecast, rank countries correctly with a rank correlation of at least 0.9, and report the tonnes of CO2 avoided by choosing the best site. I'll come back to all three.
""")

# Slide 3: data & EDA
s = content_slide('25 years of electricity data, cleaned to 133 countries',
                  'Dataset, preparation and exploratory data analysis')
remove_ph(s, 102)
table(s, 0.5, 1.6, 6.3, [
    ['Dataset', 'Rows / period', 'Use'],
    ['Our World in Data – energy (Ember, Energy Institute)', '23,377 / 1900–2025', 'Grid mix & carbon'],
    ['IEA Energy and AI scenarios', '4 scenarios / 2024–35', 'AI demand growth'],
    ['CSO Ireland data-centre metering', '40 quarters / 2015–24', 'Case study'],
], [3.0, 1.75, 1.55], size=11, name='Dataset table', row_h=0.42)
textbox(s, 0.5, 3.45, 6.3, 0.35, [('Preparation steps', {'bold': True, 'color': NAVY, 'size': 15})])
bl = textbox(s, 0.5, 3.85, 6.3, 2.4, [
    '1. Real countries only (ISO codes): 220 countries; regions removed to avoid double counting',
    '2. Years 2000–2024; 2025 hidden as a surprise test (88 countries)',
    '3. Gaps of 1–2 years filled by linear interpolation, within each country only',
    '4. New features: solar + wind share, 1/3/5-year changes, demand growth',
    '5. Grids under 5 TWh removed → 133 countries, 3,325 rows',
], size=13, name='Preparation list')
for p in bl.text_frame.paragraphs:
    p.space_before = Pt(5)
picture(s, FIG / 'fig01c_lowcarbon_vs_ci.png', 7.1, 1.55, w=5.75, h=3.6, name='EDA scatter')
stat(s, 7.1, 5.3, 1.85, 1.05, 'ρ = −0.96', 'low-carbon share vs CO₂', NAVY, 20, 'Stat rho')
stat(s, 9.05, 5.3, 1.85, 1.05, '77%', 'of countries cleaner 2014→24', GREEN, 20, 'Stat cleaner')
stat(s, 11.0, 5.3, 1.85, 1.05, 'p < 0.001', 'Wilcoxon signed-rank test', NAVY, 20, 'Stat wilcoxon')
notes(s, """
(2:00) The main dataset is Our World in Data's energy dataset, which combines Ember and the Energy Institute's Statistical Review. One row per country per year. I add the IEA's Energy and AI scenarios for demand growth and the Irish Central Statistics Office's metered data-centre electricity for the case study.
Preparation: I kept only real countries using ISO codes, because the file also contains regions like 'Europe' that would double count. I kept 2000 to 2024 and hid 2025 completely so I could test against it at the end. Small gaps were filled by linear interpolation within each country, never across countries. I engineered features such as the five-year change in carbon intensity and the solar-plus-wind share, and removed grids below 5 TWh because they are too small to host an AI campus. That leaves 133 countries.
EDA: the Spearman correlation between low-carbon share and carbon intensity is -0.96. A Wilcoxon signed-rank test confirms grids really did get cleaner between 2014 and 2024: 77% of countries improved, p below 0.001. So grids move, and that is why we need a forecast.
""")

# Slide 4: approach
s = content_slide('Approach: forecast the grid, group countries, rank sites',
                  'Selected data science and machine-learning techniques')
remove_ph(s, 102)
steps = [('Data', '133 countries\n2000–2024', NAVY), ('Features', '18 inputs per\ncountry-year', NAVY),
         ('Time split', 'train ≤ 2018\ntest 2019–24', ORANGE), ('Forecast', '5 models\ncompared', BLUE),
         ('Cluster', 'K-means\nk = 5', BLUE), ('Rank', 'siting score\n70/20/10', GREEN), ('Website', 'decision\ntool', GREEN)]
x0, bw, gap, y = 0.5, 1.55, 0.255, 1.65
for i, (head, sub, col) in enumerate(steps):
    x = x0 + i * (bw + gap)
    b = box(s, x, y, bw, 1.25, fill=col, name=f'Pipeline {head}')
    textbox(s, x + 0.05, y + 0.1, bw - 0.1, 1.05, [(head, {'bold': True, 'size': 15, 'color': WHITE, 'align': PP_ALIGN.CENTER}),
                                                (sub, {'size': 11, 'color': WHITE, 'align': PP_ALIGN.CENTER, 'space': 3})],
            anchor=MSO_ANCHOR.MIDDLE, name=f'Pipeline {head} text')
    if i < len(steps) - 1:
        a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + bw + 0.03), Inches(y + 0.5), Inches(gap - 0.06), Inches(0.25))
        a.fill.solid(); a.fill.fore_color.theme_color = GREY; a.line.fill.background(); a.name = f'Arrow {i}'
choices = [
    ('Time-based split, not random', 'A random split would let the model see the future. Validation (to 2015) chooses the model; the test (2019–24) is used once; real 2025 data is a final check.'),
    ('Baselines first', '“No change” and a linear trend set the bar. A model is only useful if it beats them (KPI 1).'),
    ('Ridge, random forest, gradient boosting', 'From simple and explainable to flexible. Trees capture non-linear effects such as coal-heavy grids that add wind fast (Breiman, 2001; Friedman, 2001).'),
    ('Quantile models + permutation importance', 'An 80% range for every forecast, and which inputs drive it, so the decision-maker sees uncertainty.'),
    ('K-means + silhouette, PCA to plot', 'Unsupervised groups of similar grids; k chosen from 3–6 by silhouette (Rousseeuw, 1987).'),
    ('Ireland: four growth models', 'Linear, exponential, damped trend and logistic, compared on 2023–24 and checked on 2025.'),
]
for i, (h, t) in enumerate(choices):
    col, row = i % 2, i // 2
    x, yy = 0.5 + col * 6.2, 3.15 + row * 1.08
    textbox(s, x, yy, 6.0, 1.0, [(h, {'bold': True, 'size': 13, 'color': NAVY}), (t, {'size': 11.5, 'space': 2})], name=f'Choice {i+1}')
notes(s, """
(2:00) Here is the whole method on one line. From the cleaned data I build 18 features for each country and year: its current carbon intensity, how fast it has been changing, its mix of coal, gas, nuclear, hydro, solar and wind, and demand growth. The target is how much carbon intensity changes 1 to 6 years later.
The most important design choice is the split. Because this is forecasting, I split by time, not randomly. Models are chosen on a validation period, 2016 to 2021, and then tested once on 2019 to 2024, using only data available in 2018. Real 2025 data, published after the training data, is a final surprise check.
I compare two baselines with three machine-learning models, from simple ridge regression to random forest and gradient boosting. I add quantile models for an 80% range, and permutation importance to explain the drivers.
Then K-means groups similar grids, with k chosen by silhouette score, and a siting score ranks countries: 70% emissions, 20% grid pressure, 10% uncertainty. Everything feeds the website.
""")

# Slide 5: demo 1 notebook
s = prs.slides.add_slide(L_DEMO)
ph(s, 100).text = 'Live Demo 1: the Jupyter notebook'
ph(s, 100).text_frame.paragraphs[0].runs[0].font.size = Pt(28)
ph(s, 101).text = 'Python 3.12 · pandas · scikit-learn · statsmodels · VS Code'
bullets(s, 102, [
    ('Show live', {'head': True, 'space': 0}),
    'Part 3: cleaning, rows printed after every step (23,377 → 3,325)',
    'Part 4: EDA charts, correlation matrix and Wilcoxon test',
    'Part 5.3: one training example worked by hand (Ireland 2018 → 2021)',
    'Part 5.5: the time-based train / validation / test split',
    'Part 5.8: test results, random forest vs baselines',
    'Part 6: K-means silhouette scores and the five named groups',
    'Part 7.2: France worked example, 841 GWh × forecast g/kWh',
], size=14)
ph(s, 102).width = Inches(5.6)
picture(s, SHOTS / 'nb_split.png', 6.45, 1.55, w=6.4, h=4.7, name='Notebook screenshot', border=True)
notes(s, """
(4:30) Switch to VS Code. The notebook is ai_datacentre_step_by_step.ipynb, already run so we don't wait for training (about 4 minutes on my laptop).
1. Part 3: show that each cleaning step prints the row count, so the preparation can be checked: 23,377 rows down to 3,325 country-years for 133 countries.
2. Part 4: scroll through the histogram, trends and correlation matrix; point at the Wilcoxon p-value.
3. Part 5.3: the worked example. Ireland in 2018 had a carbon intensity of X; by 2021 it was Y; the model learns that change from the features above it.
4. Part 5.5: the split table. Training only uses answers known by the cut-off year. This is what stops the model from cheating.
5. Part 5.8: the honest test score. Random forest 35.8 vs 40.0 for no change.
6. Part 6: silhouette scores. k=2 scores highest but only splits clean vs dirty, so I choose the best k between 3 and 6, which is 5.
7. Part 7.2: France worked example, to show the siting maths is transparent.
If the live demo fails: backup slide 11 and the recorded video.
""")

# Slide 6: evaluation
s = content_slide('Random forest cuts forecast error 11% on unseen years',
                  'Model evaluation: test set 2019–2024 (forecasts made with data up to 2018)')
remove_ph(s, 102)
table(s, 0.5, 1.6, 6.2, [
    ['Model', 'MAE', 'RMSE', 'Rank ρ'],
    ['No-change baseline', '40.0', '60.9', '0.95'],
    ['Linear-trend baseline', '51.7', '85.6', '0.90'],
    ['Ridge regression', '36.9', '54.8', '0.96'],
    ['Random forest (chosen on validation)', '35.8', '56.1', '0.95'],
    ['Gradient boosting (tuned)', '35.1', '53.0', '0.96'],
], [3.2, 1.0, 1.0, 1.0], size=12, highlight_row=4, name='Results table', row_h=0.4)
textbox(s, 0.5, 4.1, 6.2, 0.3, [('MAE and RMSE in gCO₂/kWh across 798 country-year forecasts; rank ρ for 2024.', {'size': 10.5, 'color': GREY})])
stat(s, 0.5, 4.55, 1.95, 1.65, '−11%', 'error vs no change\n(KPI 1 met)', GREEN, 26, 'Stat error')
stat(s, 2.6, 4.55, 1.95, 1.65, '0.95', 'rank correlation\n(KPI 2 met)', GREEN, 26, 'Stat rank')
stat(s, 4.7, 4.55, 2.0, 1.65, '15.4 vs 15.5', 'real 2025, 88 countries:\nonly level with baseline', ORANGE, 20, 'Stat 2025')
picture(s, FIG / 'fig05_forecast_test.png', 6.95, 1.55, w=5.9, h=3.2, name='Test chart')
textbox(s, 6.95, 4.85, 5.9, 1.4, [
    ('Honest reading', {'bold': True, 'color': NAVY, 'size': 13}),
    ('Gains grow with the horizon: one year ahead grids barely move. The 80% range held 70% of the time, so uncertainty is slightly under-stated. Gradient boosting scored best on test, but I kept the model chosen on validation to avoid tuning on the test set.', {'size': 11.5, 'space': 3}),
], name='Honest reading')
notes(s, """
(2:00) These are the honest test results: every model trained only on data up to 2018, forecasting 2019 to 2024.
All three machine-learning models beat both baselines. Random forest's average error is 35.8 grams per kWh versus 40.0 for no change: 11% lower. KPI 1 met. Its rank correlation for 2024 is 0.95, so KPI 2 is met, although the no-change baseline ranks almost as well, because countries' order changes slowly.
Two honest points. First, gradient boosting scored slightly better on the test set. I still report random forest, because it won on the validation set, and switching after seeing test results would be tuning on the test set. Second, on real 2025 data the model is only level with the baseline (15.4 vs 15.5): one year ahead, grids barely change. The left chart shows the advantage grows with the horizon, which is what matters for a 2026 to 2030 decision.
The 80% prediction interval covered 70% of outcomes, so the uncertainty is a little too narrow. I flag that on the website.
""")

# Slide 7: demo 2 website
s = prs.slides.add_slide(L_DEMO)
ph(s, 100).text = 'Live Demo 2: the siting website'
ph(s, 100).text_frame.paragraphs[0].runs[0].font.size = Pt(28)
ph(s, 101).text = 'Static HTML, CSS and JavaScript with Chart.js, deployed on Vercel from GitHub'
bullets(s, 102, [
    ('Show live', {'head': True, 'space': 0}),
    'Siting: change IT load, PUE and utilisation; the ranking and kt CO₂ update instantly',
    'Filter by group, e.g. “Clean & stable grids”',
    'Country: Ireland vs France, history and 2030 forecast with 80% range',
    'AI scenarios: move the slider for the share of new AI demand on clean grids',
    'Ireland: four growth models and the 2025 check',
    'About: method, KPIs and limitations',
], size=14)
ph(s, 102).width = Inches(5.6)
picture(s, SHOTS / 'web_siting.png', 6.45, 1.55, w=6.4, h=4.7, name='Website screenshot', border=True)
notes(s, """
(3:30) Switch to the browser: [your Vercel URL].
1. Siting view. The decision-maker's question is answered at the top: France is the best site, about 27 kt of CO2 a year for a 100 MW campus, around 345 kt a year less than the median candidate. Change IT load to 300 MW to show everything recalculates in the browser.
2. Filter to 'Clean & stable grids'.
3. Country view: Ireland compared with France. Actual history, then the forecast to 2030 with its 80% band.
4. AI scenarios: choose Base, then move the slider from 0% to 100% of new demand on clean grids and watch the CO2 fall.
5. Ireland: the share of electricity used by data centres, and how each growth model compares with the real 2025 figure.
6. About: method, test metrics and limitations, so a user knows how far to trust it.
Explain the score: 70% emissions, 20% grid share, 10% uncertainty, all as percentile ranks.
""")

# Slide 8: insights
s = content_slide('Build on clean, stable grids, and do not overload one grid',
                  'Key insights and business recommendations')
remove_ph(s, 102)
cards = [
    ('About 345 kt CO₂ a year avoided', 'Siting one 100 MW campus in France (27 kt a year) instead of the median candidate (about 370 kt). Norway, Sweden, Switzerland and Finland are close behind.',
     'Shortlist the “Clean & stable grids” group first.', GREEN),
    ('122 Mt CO₂ a year at stake by 2030', 'IEA Base case: 530 TWh of new AI demand emits 188 Mt at today’s location mix, versus 66 Mt if built on clean grids.',
     'Make forecast grid carbon a formal siting criterion, not an afterthought.', BLUE),
    ('Ireland: 5% → 23% of electricity', 'Data centres grew 22% a year; growth slowed to about 10% in 2024–25 as grid limits bit. They could reach 31–36% of demand by 2030.',
     'Weigh grid pressure, not just carbon; avoid crowding one grid.', ORANGE),
]
for i, (head, body, action, col) in enumerate(cards):
    x = 0.5 + i * 4.18
    box(s, x, 1.6, 3.98, 3.85, name=f'Insight {i+1}')
    bar = box(s, x, 1.6, 3.98, 0.12, fill=col, shape=MSO_SHAPE.RECTANGLE, name=f'Insight {i+1} bar')
    textbox(s, x + 0.25, 1.9, 3.5, 3.45, [
        (head, {'bold': True, 'size': 20, 'color': NAVY}),
        (body, {'size': 14.5, 'space': 10}),
        ('Recommendation', {'bold': True, 'size': 13, 'color': col, 'space': 14}),
        (action, {'size': 14.5, 'space': 3}),
    ], name=f'Insight {i+1} text')
box(s, 0.5, 5.65, 12.34, 0.6, fill=NAVY, name='Shortlist banner')
textbox(s, 0.75, 5.65, 11.9, 0.6, [('Recommended shortlist for a 2026–2030 AI campus:  France · Norway · Sweden · Switzerland · Finland', {'size': 16, 'bold': True, 'color': WHITE})], anchor=MSO_ANCHOR.MIDDLE, name='Shortlist text')
notes(s, """
(1:30) Three insights, each with a number and a decision.
One: location dominates. A 100 MW campus in France emits about 27 kt a year; the median candidate about 370 kt. That is roughly 345 kt a year avoided, KPI 3. Recommendation: shortlist the Clean and stable group first.
Two: at industry scale, if the IEA Base case's new AI demand is built in today's location mix it emits about 188 Mt a year by 2030; on clean grids, about 66 Mt. That 122 Mt gap is similar to a mid-sized European country's emissions.
Three: Ireland shows the limit of one clean-ish grid. Data centres went from 5% to 23% of electricity in ten years, and growth has slowed as connections were restricted. So grid pressure must be part of the score, which is why it carries 20%.
""")

# Slide 9: critical evaluation & ethics
s = content_slide('What the tool cannot tell you yet',
                  'Critical evaluation, limitations and responsible use')
remove_ph(s, 102)
cols = [
    ('Strengths', GREEN, ['Honest time-based testing, plus a real 2025 check', 'Beats baselines; ranks countries well', 'Transparent score; user can change the campus size', 'Reproducible: fixed seeds, public data, code on GitHub']),
    ('Limitations', ORANGE, ['National averages hide regional grids (e.g. US states)', 'Ignores green-power contracts (PPAs) and hourly matching', 'No water, land, latency, price or political risk', 'IEA scenarios and 2030 forecasts are uncertain; 80% range ran narrow']),
    ('Responsible use', BLUE, ['Only public, aggregated country data: no personal data, so UK GDPR risk is low', 'Risk of shifting load onto small grids: grid-share weight protects host communities', 'Screening tool to support, not replace, site due diligence']),
]
for i, (head, col, items) in enumerate(cols):
    x = 0.5 + i * 4.18
    box(s, x, 1.6, 3.98, 3.85, name=f'{head} card')
    box(s, x, 1.6, 3.98, 0.12, fill=col, shape=MSO_SHAPE.RECTANGLE, name=f'{head} bar')
    lines = [(head, {'bold': True, 'size': 18, 'color': NAVY})]
    for it in items:
        lines.append(('• ' + it, {'size': 14.5, 'space': 9}))
    textbox(s, x + 0.25, 1.9, 3.5, 3.45, lines, name=f'{head} text')
box(s, 0.5, 5.65, 12.34, 0.6, fill=NAVY, name='Use banner')
textbox(s, 0.75, 5.65, 11.9, 0.6, [('Use it as a first-stage screen, then check shortlisted sites with regional grid, water and price data', {'size': 16, 'bold': True, 'color': WHITE})], anchor=MSO_ANCHOR.MIDDLE, name='Use text')
notes(s, """
(1:00) Being honest about limits. The strength of the project is evaluation: a time-based test, baselines, and a real 2025 check.
Limitations: national averages hide big regional differences, for example between US states. I ignore power-purchase agreements, water and land, and the IEA scenarios themselves are uncertain. The 80% interval was a little narrow.
Ethics: all data is public and aggregated by country, so there is no personal data. The ethical risk is different: a ranking could push large loads onto small grids and raise local prices or delay other users' connections. That is why grid share carries 20% of the score. The tool screens countries; it does not replace site due diligence.
""")

# Slide 10: summary & next steps
s = content_slide('From 25 years of grid data to one siting decision',
                  'Summary and next steps')
remove_ph(s, 102)
textbox(s, 0.5, 1.7, 12.3, 1.1, [
    ('Problem → solution → impact', {'bold': True, 'size': 16, 'color': NAVY}),
    ('Where to build an AI data centre → forecast grid carbon to 2030, group and rank 82 candidate countries → about 345 kt CO₂ a year avoided per campus, and up to 122 Mt a year across the industry by 2030.', {'size': 17, 'space': 6}),
], name='Summary')
nexts = [('Regional grids', 'Sub-national data (US states, Chinese provinces, EU bidding zones)'),
         ('Hourly carbon', 'Hourly data to value 24/7 clean-power matching and PPAs'),
         ('More criteria', 'Water stress, electricity price, latency and grid connection queues'),
         ('Better uncertainty', 'Conformal prediction to make the 80% range hold 80%')]
for i, (h, t) in enumerate(nexts):
    x = 0.5 + i * 3.1
    box(s, x, 3.3, 2.95, 2.0, name=f'Next {i+1}')
    textbox(s, x + 0.2, 3.45, 2.55, 1.75, [(h, {'bold': True, 'size': 17, 'color': BLUE}), (t, {'size': 14, 'space': 6})], name=f'Next {i+1} text')
textbox(s, 0.5, 5.6, 12.3, 0.6, [('Thank you. Questions?', {'bold': True, 'size': 24, 'color': NAVY})], name='Thanks')
notes(s, """
(0:30) In one sentence: a developer asking where to build an AI data centre gets a tested forecast of every grid to 2030, a grouping of similar countries and a ranking, which shows that the right choice avoids about 345 kt of CO2 a year for one campus.
Next steps: regional and hourly grid data, more siting criteria like water and price, and conformal prediction so the uncertainty range is reliable.
Thank you. I'm happy to take questions.
""")

# Slide 11: backup
s = content_slide('Backup: references and demo screenshots', None)
remove_ph(s, 102)
refs = [
    'Breiman, L. (2001) ‘Random forests’, Machine Learning, 45(1), pp. 5–32.',
    'CSO (2025) Data Centres Metered Electricity Consumption 2024. Cork: Central Statistics Office.',
    'Friedman, J.H. (2001) ‘Greedy function approximation: a gradient boosting machine’, Annals of Statistics, 29(5), pp. 1189–1232.',
    'Hyndman, R.J. and Athanasopoulos, G. (2021) Forecasting: principles and practice. 3rd edn. Melbourne: OTexts.',
    'IEA (2025) Energy and AI. Paris: International Energy Agency.',
    'James, G. et al. (2023) An introduction to statistical learning with applications in Python. Cham: Springer.',
    'Ritchie, H., Rosado, P. and Roser, M. (2023) Energy. Our World in Data.',
    'Rousseeuw, P.J. (1987) ‘Silhouettes’, J. Computational and Applied Mathematics, 20, pp. 53–65.',
    'Full list in the report. Recorded demo: [link to backup video]',
]
textbox(s, 0.5, 1.35, 5.6, 5.0, [(r, {'size': 11, 'space': 6}) for r in refs], name='References')
picture(s, SHOTS / 'nb_test.png', 6.3, 1.25, w=6.55, h=2.5, name='Backup notebook', border=True)
picture(s, SHOTS / 'web_ireland.png', 6.3, 3.85, w=6.55, h=2.45, name='Backup website', border=True)
notes(s, 'Show only if a demo fails or someone asks for a source. Top: notebook test results. Bottom: website Ireland view. The full reference list is in the report.')

prs.save(OUT)
print('saved', OUT)
