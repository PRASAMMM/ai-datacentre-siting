// Builds the BDA25701 reflective report (.docx) in the style of the Ravensbourne report template.
const fs = require('fs');
const path = require('path');
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, WidthType, ShadingType,
  AlignmentType, HeadingLevel, PageBreak, TableOfContents, Footer, PageNumber, BorderStyle, LevelFormat,
  TabStopType,
} = require('docx');

const ROOT = path.resolve(__dirname, '..');
const FIG = path.join(ROOT, 'reports', 'figures');
const OUT = path.join(ROOT, 'deliverables', 'BDA25701_AI_Datacentre_Siting_Reflective_Report.docx');
const FONT = 'Times New Roman';
const HEAD = '0F4761';
const GREY = '6B7686';
const CONTENT_W = 9026; // A4 minus 1-inch margins, in DXA

// ---------- helpers ----------------------------------------------------------------------------------------------------
function runs(text, base = {}) {
  // **bold** and _italic_ markup
  const out = [];
  const re = /(\*\*[^*]+\*\*|_[^_]+_)/g;
  let last = 0, m;
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), ...base }));
    const t = m[0];
    if (t.startsWith('**')) out.push(new TextRun({ text: t.slice(2, -2), bold: true, ...base }));
    else out.push(new TextRun({ text: t.slice(1, -1), italics: true, ...base }));
    last = m.index + t.length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), ...base }));
  return out;
}
const P = (text, opts = {}) => new Paragraph({ children: runs(text), alignment: AlignmentType.JUSTIFIED, spacing: { after: 140, line: 288 }, ...opts });
const H1 = (text) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(text)] });
const H2 = (text) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(text)] });
const bullet = (text) => new Paragraph({ children: runs(text), numbering: { reference: 'bullets', level: 0 }, alignment: AlignmentType.JUSTIFIED, spacing: { after: 80, line: 276 } });
const caption = (text) => new Paragraph({ children: runs(text, { italics: true, size: 20, color: GREY }), alignment: AlignmentType.CENTER, spacing: { before: 60, after: 220 } });
const tableCaption = (text) => new Paragraph({ children: runs(text, { italics: true, size: 20, color: GREY }), spacing: { before: 120, after: 80 }, keepNext: true });

function figure(file, widthIn, cap) {
  const buf = fs.readFileSync(file);
  // read PNG size from header
  const w = buf.readUInt32BE(16), h = buf.readUInt32BE(20);
  const wpx = Math.round(widthIn * 96), hpx = Math.round(wpx * h / w);
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120 },
      children: [new ImageRun({ type: 'png', data: buf, transformation: { width: wpx, height: hpx },
        altText: { title: cap, description: cap, name: path.basename(file) } })] }),
    caption(cap),
  ];
}

const border = { style: BorderStyle.SINGLE, size: 4, color: 'BFC7D5' };
const borders = { top: border, bottom: border, left: border, right: border };
function table(rows, widths, { highlight = -1, size = 20 } = {}) {
  const total = widths.reduce((a, b) => a + b, 0);
  return new Table({
    width: { size: total, type: WidthType.DXA }, columnWidths: widths,
    rows: rows.map((row, i) => new TableRow({
      tableHeader: i === 0,
      children: row.map((val, j) => new TableCell({
        borders, width: { size: widths[j], type: WidthType.DXA },
        shading: { type: ShadingType.CLEAR, color: 'auto', fill: i === 0 ? '1F3864' : (i === highlight ? 'E3F1E8' : (i % 2 ? 'FFFFFF' : 'F2F5FA')) },
        margins: { top: 60, bottom: 60, left: 100, right: 100 },
        children: [new Paragraph({ alignment: j === 0 ? AlignmentType.LEFT : AlignmentType.RIGHT,
          children: [new TextRun({ text: String(val), size, bold: i === 0 || i === highlight, color: i === 0 ? 'FFFFFF' : '1B1F2A' })] })],
      })),
    })),
  });
}
const code = (lines) => lines.map((l, i) => new Paragraph({
  children: [new TextRun({ text: l || ' ', font: 'Courier New', size: 17 })],
  shading: { type: ShadingType.CLEAR, color: 'auto', fill: 'F2F5FA' }, spacing: { after: 0, line: 240 },
}));

// ---------- title page -------------------------------------------------------------------------------------------------
const logo = fs.readFileSync('/tmp/rep/logo.png');
const centre = (children, after = 120) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after }, children });
const titlePage = [
  centre([new ImageRun({ type: 'png', data: logo, transformation: { width: 300, height: 100 }, altText: { title: 'Ravensbourne University London', description: 'Ravensbourne University London logo', name: 'logo' } })], 600),
  centre([new TextRun({ text: 'MSc in Business & Data Analytics', bold: true, size: 36 })], 160),
  centre([new TextRun({ text: 'Module Title: ', bold: true, size: 26 }), new TextRun({ text: 'Data Science Concepts', size: 26 })]),
  centre([new TextRun({ text: 'Module Code: ', bold: true, size: 26 }), new TextRun({ text: 'BDA25701', size: 26 })]),
  centre([new TextRun({ text: 'Assessment: ', bold: true, size: 26 }), new TextRun({ text: 'Reflective Report (Part B, 40%)', size: 26 })], 600),
  centre([new TextRun({ text: 'Project Title: ', bold: true, size: 32 }), new TextRun({ text: 'Where Should the Next AI Data Centre Go? Forecasting Grid Carbon Intensity to Site AI Infrastructure', size: 32 })], 200),
  centre([new TextRun({ text: 'Business Problem: ', bold: true, size: 22 }), new TextRun({ text: 'Which country should a developer choose for a new AI data centre so that its electricity causes the least CO₂ in 2026–2030 without overloading the local grid?', size: 22 })], 200),
  centre([new TextRun({ text: 'Submission Date: ', bold: true, size: 24 }), new TextRun({ text: '10 December 2026', size: 24 })]),
  centre([new TextRun({ text: 'Word Count: ', bold: true, size: 24 }), new TextRun({ text: '__WORDS__ words (Sections 1 to 5)', size: 24 })], 1400),
  new Paragraph({ tabStops: [{ type: TabStopType.RIGHT, position: CONTENT_W }], children: [new TextRun({ text: 'Submitted by:', bold: true, size: 24 }), new TextRun({ text: '\tSubmitted to:', bold: true, size: 24 })] }),
  new Paragraph({ tabStops: [{ type: TabStopType.RIGHT, position: CONTENT_W }], children: [new TextRun({ text: '[Student name]', size: 24 }), new TextRun({ text: '\tDr Shahera Hossain', size: 24 })] }),
  new Paragraph({ children: [new TextRun({ text: '[Student ID]', size: 24 })] }),
  new Paragraph({ children: [new PageBreak()] }),
  new Paragraph({ children: [new TextRun({ text: 'AI Declaration Form', bold: true, size: 32, color: HEAD })], spacing: { after: 200 } }),
  new Table({ width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [CONTENT_W], rows: [new TableRow({ children: [new TableCell({
    borders: { top: { style: BorderStyle.DASHED, size: 6, color: 'D98B1E' }, bottom: { style: BorderStyle.DASHED, size: 6, color: 'D98B1E' }, left: { style: BorderStyle.DASHED, size: 6, color: 'D98B1E' }, right: { style: BorderStyle.DASHED, size: 6, color: 'D98B1E' } },
    width: { size: CONTENT_W, type: WidthType.DXA }, shading: { type: ShadingType.CLEAR, color: 'auto', fill: 'FFF8EC' }, margins: { top: 200, bottom: 200, left: 200, right: 200 },
    children: [
      new Paragraph({ children: [new TextRun({ text: 'Insert your completed Ravensbourne AI declaration form here, straight after the title page.', size: 22 })], spacing: { after: 120 } }),
      new Paragraph({ children: [new TextRun({ text: 'Declare the AI assistance used for code, the website and drafting (see Section 5.2). This project uses only public, aggregated data, so no ethics form is needed.', size: 22 })] }),
    ] })] })] }),
  new Paragraph({ children: [new PageBreak()] }),
  new Paragraph({ children: [new TextRun({ text: 'Table of Contents', bold: true, size: 32, color: HEAD })], spacing: { after: 200 } }),
  new TableOfContents('Table of Contents', { hyperlink: true, headingStyleRange: '1-2' }),
  new Paragraph({ children: [new PageBreak()] }),
];

// ---------- body (Sections 1–5 are counted) ---------------------------------------------------------------------------
const body = [
  H1('1. Introduction and Business Problem'),
  H2('1.1 Business Problem'),
  P('Artificial intelligence has made data centres one of the fastest-growing sources of electricity demand. The International Energy Agency estimates that data centres used about 415 TWh in 2024 and projects around 945 TWh by 2030 in its Base case (IEA, 2025); such estimates are sensitive to efficiency assumptions (Masanet et al., 2020; de Vries, 2023). For a company building an AI campus, the CO₂ caused by that electricity depends more on where the campus is built than on almost any engineering choice: in 2024 the carbon intensity of national grids in my data ranged from about 23 to over 1,300 gCO₂/kWh.'),
  P('The decision-maker is a **data-centre developer or investor** shortlisting countries for a 100 MW AI campus. The decision lasts 15–20 years and is hard to reverse, yet grids are changing quickly, so today’s carbon intensity is a poor guide to 2026–2030. The business problem is therefore a forecasting and ranking problem: which countries will have the cleanest electricity during the campus’s first five years, and which grids can absorb the extra load without strain?'),
  H2('1.2 Objectives and Expected Value'),
  P('The project had three objectives: (1) forecast grid carbon intensity for 133 countries to 2030, with uncertainty; (2) group countries with similar grid profiles; and (3) rank candidate countries with a transparent score, delivered through an interactive website. A case study of Ireland, where data centres already use almost a quarter of electricity, tests the grid-pressure side of the problem.'),
  P('Following Provost and Fawcett (2018), I fixed three KPIs before modelling: **KPI 1**, forecast mean absolute error (MAE) lower than a “no change” baseline on unseen years; **KPI 2**, a Spearman rank correlation of at least 0.9 between forecast and actual country rankings, because siting is a ranking decision; and **KPI 3**, tonnes of CO₂ avoided by the best site compared with the median candidate. The value is both commercial (lower reported Scope 2 emissions and less risk of a “stranded” high-carbon asset) and environmental.'),

  H1('2. Data Understanding and Preparation'),
  H2('2.1 Datasets'),
  P('Table 1 summarises the three sources. The main dataset is Our World in Data’s energy dataset (Ritchie, Rosado and Roser, 2023), which combines Ember (2025) and the Energy Institute (2025). It is secondary, aggregated and openly licensed, which suits a reproducible prototype, but it means I inherit the providers’ methods, such as how imports and emission factors are treated.'),
  tableCaption('Table 1: Datasets used'),
  table([
    ['Dataset', 'Size and format', 'Period', 'Role'],
    ['OWID energy (Ember, Energy Institute)', '23,377 rows × 130 columns, CSV', '1900–2025', 'Grid mix and carbon'],
    ['IEA Energy and AI scenarios', '4 scenarios, entered from report', '2024–2035', 'AI demand growth'],
    ['CSO Ireland data-centre metering', '40 quarters + 2025 total, CSV', '2015–2025', 'Case study'],
  ], [3226, 2600, 1300, 1900]),
  H2('2.2 Data Quality and Preparation'),
  P('I removed regional aggregates such as “Europe” by keeping only rows with three-letter ISO codes (220 countries), because aggregates would double-count. I kept 2000–2024 and **hid 2025 completely** (88 countries had reported it) as a genuine out-of-time check. Between 3% and 7% of values were missing; gaps of up to two years were filled by linear interpolation **within each country only**, never extrapolated or borrowed across countries, to avoid leaking information. Grids below 5 TWh were removed as too small to host an AI campus, leaving 133 countries and 3,325 country-years. I engineered features for the solar-plus-wind share, 1-, 3- and 5-year changes, and five-year demand growth. Extreme values such as Turkmenistan (about 1,300 g/kWh) were kept because they are real.'),
  H2('2.3 Exploratory Data Analysis'),
  P('Carbon intensity is right-skewed, so I used non-parametric statistics. Low-carbon share and carbon intensity have a Spearman correlation of −0.96, while coal and gas shares are positively correlated with it (Figure 1). A Wilcoxon signed-rank test on the same countries in 2014 and 2024 showed a significant fall (median 449 to 378 g/kWh, p < 0.001); 102 of 133 countries (77%) became cleaner. The EDA shaped the modelling: grids clearly move, at speeds linked to their generation mix, so the target should be the **change** in carbon intensity, and mix shares and recent trends should be features.'),
  ...figure(path.join(FIG, 'fig03_correlations.png'), 4.3, 'Figure 1: Spearman correlation matrix of grid variables, 2024'),

  H1('3. Data Science and Machine Learning Approach'),
  H2('3.1 Problem Framing and Validation Design'),
  P('Figure 2 shows the end-to-end pipeline. I framed forecasting as supervised regression on a panel: each example is a country in an origin year _t_, described by 18 features, with the target being the change in carbon intensity _h_ = 1–6 years later (13,167 examples). Predicting change makes “no change” a natural baseline and lets one model learn patterns shared across countries, which matters because each country has only 25 annual points.'),
  ...figure('/tmp/rep/fig_pipeline.png', 6.27, 'Figure 2: End-to-end pipeline from raw data to the decision website'),
  P('Random k-fold cross-validation would let the model see the future, so I used rolling-origin evaluation (Tashman, 2000; Hyndman and Athanasopoulos, 2021). Models were compared on a **validation** period (trained on outcomes known by 2015, forecasting 2016–2021), and the chosen model was evaluated once on a **test** period (trained on outcomes known by 2018, forecasting 2019–2024). The final model, trained on all data to 2024, was checked against the hidden 2025 values.'),
  H2('3.2 Forecasting Models'),
  P('I compared two baselines, no change and a six-year linear trend, with three models of increasing flexibility: **ridge regression**, a regularised linear model that is easy to interpret (James et al., 2023); a **random forest**, which captures non-linear interactions with little tuning (Breiman, 2001); and **histogram gradient boosting** (Friedman, 2001), tuned over nine depth and learning-rate combinations on the validation set only. Quantile gradient boosting (Koenker and Bassett, 1978) produced 10th and 90th percentile forecasts, and permutation importance (Fisher, Rudin and Dominici, 2019) explained the drivers. Everything used scikit-learn (Pedregosa et al., 2011) with a fixed seed. The selection rule, set in advance, was the lowest validation MAE; the random forest won (33.0 g/kWh against 34.5 for tuned boosting and 34.6 for ridge).'),
  H2('3.3 Clustering and Siting Score'),
  P('K-means clustered the 82 candidate countries with at least 20 TWh of demand on five standardised features: forecast 2030 intensity, low-carbon share, five-year change, demand growth and grid size. The silhouette score (Rousseeuw, 1987) was highest at _k_ = 2 (0.31), but two groups only separate “clean” from “dirty”, which does not help a shortlist, so I restricted _k_ to 3–6 and chose five (0.29). Groups were named by fixed rules on their medians. For siting, the campus uses 100 MW × 8,760 h × 0.8 utilisation × 1.2 PUE = 841 GWh a year. Each country’s score combines percentile ranks of 2026–2030 emissions (70%), the campus’s share of national demand (20%) and forecast uncertainty (10%).'),
  H2('3.4 Ireland Case Study'),
  P('For Ireland I fitted four growth models to quarterly CSO data: linear, exponential, damped trend (Gardner and McKenzie, 1985) and logistic. They were trained on 2015–2022, tested on 2023–2024 and checked against the 2025 figure, published after the training data.'),

  H1('4. Results and Critical Evaluation'),
  H2('4.1 Model Performance'),
  P('Table 2 shows the test results. All three machine-learning models beat both baselines; the random forest’s MAE of 35.8 g/kWh is 11% below the no-change baseline (40.0), so **KPI 1 is met**. Figure 3 shows that the gap widens with the forecast horizon, which is what matters for a 2026–2030 decision.'),
  tableCaption('Table 2: Test results, forecasting 2019–2024 from 2018 (798 country-year forecasts)'),
  table([
    ['Model', 'MAE (g/kWh)', 'RMSE', 'Rank ρ (2024)'],
    ['No-change baseline', '40.0', '60.9', '0.95'],
    ['Linear-trend baseline', '51.7', '85.6', '0.90'],
    ['Ridge regression', '36.9', '54.8', '0.96'],
    ['Random forest (selected)', '35.8', '56.1', '0.95'],
    ['Gradient boosting (tuned)', '35.1', '53.0', '0.96'],
  ], [3826, 1700, 1700, 1800], { highlight: 4 }),
  ...figure(path.join(FIG, 'fig05_forecast_test.png'), 6.27, 'Figure 3: Test error by year (left) and 2024 actual against forecast (right)'),
  P('The evaluation also exposed weaknesses. **KPI 2 is met** (ρ = 0.95), but the no-change baseline ranks just as well, because countries’ order changes slowly; the model adds value in magnitude, not ranking. Gradient boosting scored slightly better on test, but switching after seeing test results would turn the test into a second validation set, and a difference under 1 g/kWh is within noise. On real 2025 data the model was only level with the baseline (MAE 15.4 against 15.5 across 88 countries), since grids barely change in one year. The 80% intervals covered only 70% of outcomes, so uncertainty is understated. Permutation importance showed that current intensity, solar-plus-wind share and low-carbon share drive forecasts, while demand growth contributed nothing, contrary to my expectation that fast-growing demand slows decarbonisation (Appendix C).'),
  H2('4.2 Business Findings'),
  P('The five clusters (Figure 4) separate 24 “Clean & stable” grids, such as France, Norway and Sweden, from 17 “Large fossil-heavy” grids, including the United States and China. A 100 MW campus in France, the top-ranked site, would emit about 27 kt of CO₂ a year, against about 370 kt for the median candidate, so the best choice avoids around 345 kt a year (**KPI 3**, Figure 5). At industry scale, the IEA Base case adds 530 TWh of data-centre demand by 2030; built in today’s location mix (about 355 g/kWh) it would emit about 188 Mt a year, but on clean grids (about 124 g/kWh) only 66 Mt, a gap of 122 Mt.'),
  ...figure(path.join(FIG, 'fig07_clusters.png'), 4.8, 'Figure 4: K-means siting groups (k = 5) shown on the first two principal components'),
  ...figure(path.join(FIG, 'fig08_siting_ranking.png'), 5.6, 'Figure 5: Yearly CO₂ of a 100 MW AI campus by country, 2026–2030 average'),
  P('Ireland shows the limits of one grid. Data-centre use grew 22% a year between 2015 and 2024, from 5% to 22% of electricity. The exponential model fitted 2023–2024 best (MAPE 5.2%) but over-predicted 2025 by 16.5%, while the damped trend was within 2.0%: growth slowed to about 10% after restrictions on new grid connections (CRU, 2021). A short test window rewarded the wrong model, which is a useful methodological lesson. Depending on the model, data centres could use 31–36% of Irish electricity by 2030 (Figure 6).'),
  ...figure(path.join(FIG, 'fig10_ireland.png'), 6.27, 'Figure 6: Irish data-centre electricity and its share of demand, actual and forecast'),
  H2('4.3 Limitations and Alternative Approaches'),
  P('National annual averages hide regional and hourly differences, for example between US states, and the analysis ignores power-purchase agreements, water stress, land, latency, price and political risk. The 45/25/15/15 location mix and the 70/20/10 weights are assumptions; a multi-criteria method such as the analytic hierarchy process could derive weights from stakeholders. Per-country time-series models were an alternative, but with 25 points each they would be fragile; deep learning (for example LSTMs) was not justified for so little data. The global panel approach shares information across countries, at the cost of assuming similar dynamics everywhere.'),

  H1('5. Reflection and Future Improvements'),
  H2('5.1 Challenges and Lessons Learned'),
  P('My first project, a multimodal dementia classifier combining MRI scans and clinical data, failed on practicalities: GPU libraries would not run reliably on my laptop, and the imaging data filled my disk. Changing topic late taught me to check data access, computing needs and feasibility before committing, and to keep a reproducible environment (a virtual environment outside cloud-synced folders and a pinned requirements file). In this project, sanity checks caught two errors: my first interpolation of the IEA scenarios put the Lift-Off case below the Base case in 2030, and the silhouette score preferred two clusters that were useless for decisions. Both showed that a result can be technically correct yet wrong for the business. The biggest lesson is that evaluation design matters more than algorithm choice: the time-based split, baselines and hidden 2025 data changed my conclusions far more than switching between tree models.'),
  H2('5.2 Use of AI Tools'),
  P('I used an AI assistant to help scaffold the analysis code and the website, and I have declared this on the AI declaration form. Because I could not defend code I did not understand, I rebuilt the notebook as a plain, step-by-step version that prints every intermediate result, and I checked each figure in this report against those outputs. AI-generated code needs the same testing as any other code.'),
  H2('5.3 Future Improvements'),
  bullet('**Better data:** regional and hourly carbon intensity, to value 24/7 clean-power matching and power-purchase agreements.'),
  bullet('**Calibrated uncertainty:** conformal prediction (Angelopoulos and Bates, 2023) so that the 80% interval really covers 80%.'),
  bullet('**Richer decision model:** water stress, electricity price, latency and grid-connection queues, with sensitivity analysis on the weights.'),
  bullet('**Operation:** automatic retraining when new annual data is published, with monitoring of forecast error.'),
  P('Professionally, the project strengthened my judgement more than my coding: defining KPIs first, validating honestly and stating limits clearly are practices I will keep.'),
];

// ---------- references and appendices (not counted) --------------------------------------------------------------------
const refs = [
  'Angelopoulos, A.N. and Bates, S. (2023) ‘Conformal prediction: a gentle introduction’, _Foundations and Trends in Machine Learning_, 16(4), pp. 494–591.',
  'Breiman, L. (2001) ‘Random forests’, _Machine Learning_, 45(1), pp. 5–32.',
  'Central Statistics Office (CSO) (2025) _Data Centres Metered Electricity Consumption 2024_. Cork: CSO.',
  'Central Statistics Office (CSO) (2026) _Data Centres Metered Electricity Consumption 2025_. Cork: CSO.',
  'Commission for Regulation of Utilities (CRU) (2021) _CRU Direction to the System Operators related to Data Centre grid connection processing_ (CRU/21/124). Dublin: CRU.',
  'de Vries, A. (2023) ‘The growing energy footprint of artificial intelligence’, _Joule_, 7(10), pp. 2191–2194.',
  'Ember (2025) _Global Electricity Review 2025_. London: Ember.',
  'Energy Institute (2025) _Statistical Review of World Energy 2025_. London: Energy Institute.',
  'Fisher, A., Rudin, C. and Dominici, F. (2019) ‘All models are wrong, but many are useful: learning a variable’s importance by studying an entire class of prediction models simultaneously’, _Journal of Machine Learning Research_, 20(177), pp. 1–81.',
  'Friedman, J.H. (2001) ‘Greedy function approximation: a gradient boosting machine’, _Annals of Statistics_, 29(5), pp. 1189–1232.',
  'Gardner, E.S. and McKenzie, E. (1985) ‘Forecasting trends in time series’, _Management Science_, 31(10), pp. 1237–1246.',
  'Géron, A. (2019) _Hands-On Machine Learning with Scikit-Learn, Keras, and TensorFlow_. 2nd edn. Sebastopol, CA: O’Reilly Media.',
  'Hastie, T., Tibshirani, R. and Friedman, J. (2017) _The Elements of Statistical Learning: Data Mining, Inference, and Prediction_. 2nd edn. New York: Springer.',
  'Hyndman, R.J. and Athanasopoulos, G. (2021) _Forecasting: Principles and Practice_. 3rd edn. Melbourne: OTexts.',
  'International Energy Agency (IEA) (2025) _Energy and AI_. Paris: IEA.',
  'James, G., Witten, D., Hastie, T., Tibshirani, R. and Taylor, J. (2023) _An Introduction to Statistical Learning with Applications in Python_. Cham: Springer.',
  'Koenker, R. and Bassett, G. (1978) ‘Regression quantiles’, _Econometrica_, 46(1), pp. 33–50.',
  'Masanet, E., Shehabi, A., Lei, N., Smith, S. and Koomey, J. (2020) ‘Recalibrating global data center energy-use estimates’, _Science_, 367(6481), pp. 984–986.',
  'McKinney, W. (2022) _Python for Data Analysis_. 3rd edn. Sebastopol, CA: O’Reilly Media.',
  'Pedregosa, F. et al. (2011) ‘Scikit-learn: machine learning in Python’, _Journal of Machine Learning Research_, 12, pp. 2825–2830.',
  'Provost, F. and Fawcett, T. (2018) _Data Science for Business_. 2nd edn. Sebastopol, CA: O’Reilly Media.',
  'Ritchie, H., Rosado, P. and Roser, M. (2023) ‘Energy’, _Our World in Data_. Available at: https://ourworldindata.org/energy (Accessed: 27 November 2026).',
  'Rousseeuw, P.J. (1987) ‘Silhouettes: a graphical aid to the interpretation and validation of cluster analysis’, _Journal of Computational and Applied Mathematics_, 20, pp. 53–65.',
  'Tashman, L.J. (2000) ‘Out-of-sample tests of forecasting accuracy: an analysis and review’, _International Journal of Forecasting_, 16(4), pp. 437–450.',
];
const refParas = refs.map(r => new Paragraph({ children: runs(r), spacing: { after: 120, line: 264 }, indent: { left: 360, hanging: 360 } }));

const SH = '/tmp/shots';
const appendix = [
  new Paragraph({ children: [new PageBreak()] }),
  H1('References'),
  ...refParas,
  new Paragraph({ children: [new PageBreak()] }),
  H1('Appendices'),
  H2('Appendix A: Selected Code'),
  new Paragraph({ spacing: { after: 140 }, children: [new TextRun('Time-based split, model comparison and siting score. Full code: notebooks/ai_datacentre_step_by_step.ipynb in the GitHub repository [add link]; website: [add Vercel link].')] }),
  ...code([
    'def make_split(cutoff_year):',
    "    training = panel[panel['target_year'] <= cutoff_year]  # answers known",
    "    testing = panel[panel['origin'] == cutoff_year]        # forecast from here",
    '    return training, testing',
    '',
    'train_test, test = make_split(2018)          # test: 2019-2024 from 2018',
    "model.fit(train_test[FEATURE_NAMES], train_test['y'])   # learn the change",
    "forecast = test['ci'] + model.predict(test[FEATURE_NAMES])",
    '',
    '# siting score (Part 7.3): lower ranks are better',
    "siting['score'] = 100 * (1 - (0.7 * rank_emissions",
    "                             + 0.2 * rank_grid + 0.1 * rank_uncertainty))",
  ]),
  new Paragraph({ spacing: { after: 200 }, children: [] }),
  H2('Appendix B: Website Screenshots'),
  ...figure(path.join(SH, 'web_siting.png'), 5.8, 'Figure B1: Siting view, ranking that updates with campus size, PUE and utilisation'),
  ...figure(path.join(SH, 'web_country.png'), 5.8, 'Figure B2: Country view, Ireland against France with forecast and 80% interval'),
  ...figure(path.join(SH, 'web_scenarios.png'), 5.8, 'Figure B3: AI scenarios view, share of new demand on clean grids'),
  ...figure(path.join(SH, 'web_ireland.png'), 5.8, 'Figure B4: Ireland case-study view'),
  H2('Appendix C: Additional Outputs'),
  ...figure(path.join(FIG, 'fig06_feature_importance.png'), 4.6, 'Figure C1: Permutation importance of forecast features (test set)'),
  ...figure(path.join(FIG, 'fig09_scenario_emissions.png'), 4.8, 'Figure C2: CO₂ from new AI-driven data-centre demand in 2030 by IEA scenario'),
];

// ---------- document ---------------------------------------------------------------------------------------------------
function makeDoc(wordCount) {
  const tp = titlePage.map(x => x);
  return new Document({
    creator: '[Student name]', title: 'Where Should the Next AI Data Centre Go?',
    features: { updateFields: true },
    styles: {
      default: { document: { run: { font: FONT, size: 24 } } },
      paragraphStyles: [
        { id: 'Heading1', name: 'Heading 1', basedOn: 'Normal', next: 'Normal', quickFormat: true,
          run: { font: FONT, size: 32, color: HEAD }, paragraph: { spacing: { before: 360, after: 120 }, outlineLevel: 0, keepNext: true } },
        { id: 'Heading2', name: 'Heading 2', basedOn: 'Normal', next: 'Normal', quickFormat: true,
          run: { font: FONT, size: 26, color: HEAD }, paragraph: { spacing: { before: 200, after: 80 }, outlineLevel: 1, keepNext: true } },
      ],
    },
    numbering: { config: [{ reference: 'bullets', levels: [{ level: 0, format: LevelFormat.BULLET, text: '•', alignment: AlignmentType.LEFT,
      style: { paragraph: { indent: { left: 720, hanging: 360 } } } }] }] },
    sections: [{
      properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1440, bottom: 1440, left: 1440, right: 1440 } } },
      footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [new TextRun({ children: [PageNumber.CURRENT], size: 20 })] })] }) },
      children: [...tp, ...body, ...appendix],
    }],
  });
}

// word count of Sections 1–5 (headings + paragraphs + table text)
function textOf(node) {
  let s = '';
  const walk = (o) => {
    if (!o || typeof o !== 'object') return;
    if (o.rootKey === 'w:t' && Array.isArray(o.root)) { for (const x of o.root) if (typeof x === 'string') s += x + ' '; }
    if (Array.isArray(o.root)) o.root.forEach(walk);
  };
  walk(node);
  return s;
}
let words = 0;
for (const el of body) {
  if (el instanceof Paragraph || el instanceof Table) {
    const t = textOf(el);
    words += t.split(/\s+/).filter(w => /[A-Za-z0-9]/.test(w)).length;
  }
}
console.log('words in sections 1-5:', words);
// patch the title-page placeholder
const tpIndex = titlePage.findIndex(p => textOf(p).includes('__WORDS__'));
titlePage[tpIndex] = centre([new TextRun({ text: 'Word Count: ', bold: true, size: 24 }), new TextRun({ text: `${words.toLocaleString('en-GB')} words (Sections 1 to 5)`, size: 24 })], 1400);

Packer.toBuffer(makeDoc(words)).then(buf => { fs.writeFileSync(OUT, buf); console.log('saved', OUT); });
