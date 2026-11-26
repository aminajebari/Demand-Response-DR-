# Analysis of IEA (2016) *Re-powering Markets* – Chapter 6 "Demand response"

**Source.** International Energy Agency (2016), *Re-powering Markets: Market design
and regulation during the transition to low-carbon power systems*, OECD/IEA,
Paris. Chapter 6 "Demand response", printed pages 153–172.

**Reading conventions used in this document**

| Marker | Meaning |
|---|---|
| **[IEA p.N]** | Statement taken from the report, printed page N (the PDF page is N + 1). |
| **[Our design]** | Our own proposal / implementation choice – *not* a claim of the report. |
| **[Not in source]** | Information we looked for but that the chapter does not provide. |
| **[Historical, 2016]** | A figure or situation reported in 2016 that may have changed since; it is *not* presented as today's state. |

The whole chapter (Highlights, 6.1, 6.2, 6.3, Conclusion, Figures 6.1–6.8,
Table 6.1, Boxes 6.1–6.2 and footnotes 24–28) was read in full. Figure values
are cited only when they are printed as text; several figures (6.1, 6.3, 6.5,
6.8) are graphics whose exact values cannot be read reliably from the PDF text
layer, so they are described qualitatively.

---

## 1. Chapter highlights and framing

* DR can support decarbonisation "by decreasing demand when the system is
  tight, and also by adjusting the timing of power consumption to when supply
  from low-carbon resources is more abundant" **[IEA p.153]**.
* Large consumers already respond to prices by participating directly in
  wholesale markets; smart meters and automation increasingly enable smaller
  consumers; dynamic pricing such as **critical peak pricing (CPP)** is "a
  straightforward way to tap into this potential" **[IEA p.153]**.
* Revenues from wholesale energy markets are "rarely sufficiently abundant or
  predictable" to cover the fixed cost of DR equipment **[IEA p.153]**.
* Treating DR "as generation" works (e.g. aggregators in PJM capacity markets)
  but requires complex rules and a **baseline** **[IEA p.153]**.
* Data protection is "an additional and important prerequisite" **[IEA p.153]**.
* Definition used by the chapter: DR programmes "offer the opportunity for
  electricity consumers to intentionally shift or reduce their load either in
  response to price signals or in exchange for an incentive" **[IEA p.153]**.
* **Four principal challenges**: building consumer engagement; lack of a
  supportive regulatory framework; privacy and cyber security; the large number
  of fragmented stakeholders **[IEA p.153]**.

> **Implication for our project [Our design].** The four challenges structure
> our platform: engagement → personalised digital channels (Module E);
> regulation/business models → tariff simulator (Module F); privacy → data
> minimisation, opt-in and access control (Section 11 of the brief);
> fragmentation → one integrated platform from meter data to measurement.

## 2. Section 6.1 – Benefits of demand response

### 2.1 Flexibility and renewables
* DR adjusts load to system conditions: reduce load when there is less wind and
  sun, increase it when generation is abundant **[IEA p.154]**.
* "Demand response potential typically amounts to around 15% of peak demand";
  the IEA assessed a potential that "could exceed 150 gigawatts (GW) by 2050 in
  the European Union" (Figure 6.1, modelled DR supply curve) **[IEA p.154]**.
* DR can be deployed at **four levels**: industrial (adjusting processes),
  services (automated air conditioning/lighting), residential (smart appliances,
  "minimal impacts on daily life") and transport (electric vehicles) **[IEA p.154]**.
* ICT, smart meters, smart appliances and energy management software are
  "driving down the transaction costs" of optimising the timing of consumption
  **[IEA p.155]**.

### 2.2 The three roles of DR (Figure 6.2) **[IEA p.155]**
| Role | Definition in the report | Where it appears in our platform |
|---|---|---|
| **Peak shaving** | reducing peak consumption during tight conditions, reducing the need for peak generation investment | Campaign objective `peak_reduction`; KPI "peak-load reduction %" |
| **Valley filling** | increasing or shifting consumption to hours of ample wind/solar generation | Objectives `off_peak_increase`, `renewable_utilization` (recovery hours 11–15 h, simulated solar surplus) |
| **Ramp reduction** | reducing steep ramping needs at peak time by shifting load | Visible on post-DR profiles; not a separate KPI **[Our design]** |

* If consumers are able to and interested in responding to prices, markets
  could clear at a price reflecting the value consumers place on electricity,
  which "should reduce the volatility of electricity prices" **[IEA p.155]**.

### 2.3 Networks, storage, efficiency, CO₂
* DR brings security to transmission/distribution; TSOs can use it for
  balancing; DSOs will increasingly manage the communication flow between the
  active consumer, the TSO and the generator **[IEA pp.155–156]**.
* Targeted DR could be an alternative to network reinforcement: for the UK, the
  cost of reinforcement "could be around one-third less" with optimal DR
  combined with 100 % EVs and heat pumps (Strbac, 2008) **[IEA p.156]**.
* Storage works like load shifting from the system perspective; in 2014 "99% of
  electricity storage capacity is PSH, with at least 140 GW" **[IEA p.156]**
  **[Historical, 2016]**.
* **DR ≠ energy efficiency**: DR "is mainly about shifting power demand by means
  of a price or incentive signal", efficiency "is about maximising the output
  from the use of energy" **[IEA p.156]**.
  > **[Our design]** This is why our engine labels every recommendation as
  > *load shifting*, *energy reduction* or *peak staggering*, and why shifted
  > energy is **never** counted as a saving. The "standby reduction" rule is
  > explicitly flagged as an efficiency gain.
* CO₂: shifting demand from a time when the system relies on gas/coal to a less
  carbon-intensive period can reduce emissions. Example: displacing 1 000 MW of
  subcritical coal by nuclear for 800 hours → "almost 710 000 tonnes of CO₂
  avoided", a gain of USD 19/MWh at USD 22/t (text p.157 prints "710 00"; the
  full figure is in footnote 24) **[IEA p.157]**.
  > **[Our design]** This example is a *marginal displacement* case, not a grid
  > emission factor. We therefore **do not** compute CO₂ by default; the
  > platform only multiplies *avoided* energy by a factor if the user configures
  > a documented one (`DR_EMISSION_FACTOR_KG_PER_KWH`). The CO₂ effect of
  > *shifting* depends on marginal emission rates **[Not in source]** and is not
  > estimated.

### 2.4 Automation, data and the "big data" challenge
* Large-scale DR "will inevitably require the development of automated
  solutions"; key technologies include building management, digital
  thermostats, automated lighting, remote-control pumps **[IEA p.157]**.
* Figure 6.3 shows the sources of DR in PJM (2014/15 delivery year) by end use
  (manufacturing, lighting, refrigerators, HVAC, on-site generation, water
  heaters, plug load 0.5 %, batteries 0.01 %) **[IEA p.157]**. The pie-chart
  shares of the larger categories cannot be attributed reliably from the text
  layer, so we do not quote them.
* New smart meters "allow data to be collected hourly", a "tremendous change";
  big data requires "appropriate analytical software for a better assessment of
  current market needs and consumer behaviour" **[IEA p.157]**; such software
  "has been developed by specialised companies rather than utilities"
  **[IEA p.158]**.

> **Tension with our "no-wire" brief [Our design].** The IEA stresses that
> *large-scale* DR will need automation **[IEA p.157]**. Our project
> deliberately tests the opposite end: what can be obtained with **behavioural
> change only**, using existing hourly meter data and features appliances
> already have (delay-start, charger timers, thermostats). We present this as a
> complementary, low-cost first step, not as a substitute for automation.

### 2.5 Privacy and cyber security **[IEA p.158]**
* Secure transmission and protection of consumer data are "a vital prerequisite".
* DR data will be handled by generators, utilities, consumers, DSOs and TSOs;
  consumers "will have to agree to disclose data".
* Two risks: network attacks (malicious or not) and non-malicious events
  (equipment failure, user/administrator errors); a risk-assessment process is
  needed.
* A clear consent mechanism: "opt in" or a default with detailed information
  and the ability to opt out; regulators must set rules for infringements
  (CEER, 2012).

> **[Our design]** Pseudonymous IDs only, no personal data, opt-in flag
> respected by the targeting engine, API-key protection of write operations,
> input validation, restrictive CORS. See the technical report (Security).

## 3. Section 6.2 – Participation of demand in electricity markets

### 3.1 Three mechanisms (Hogan, 2010) **[IEA p.158]**
1. **Dynamic pricing** – the final consumer adjusts to prices.
2. **Explicit contracts** – the consumer buys a fixed quantity and re-sells the
   surplus not consumed.
3. **"Imputed demand response"** – consumption is estimated against a
   **baseline** and the resulting DR participates in markets as generation.

Figure 6.4 **[IEA p.159]** summarises: DR can *be a response to prices*
(reduced capacity requirements, ToU/dynamic pricing) or *be treated as a
generation resource* (capacity markets, energy markets, reserve/ancillary
services).

### 3.2 Wholesale energy markets **[IEA pp.159–160]**
* Large industrial consumers buy forward and re-sell on short-term markets
  when prices are very high; billing is on metered consumption.
* Small consumers cannot participate directly: **retailers aggregate** them and
  can offer real-time prices, CPP or peak-time rebates **[IEA p.159]**.
* Without smart meters, retailers "cannot know if consumers actually respond"
  (footnote 25) **[IEA p.159]**.
* Wholesale prices "might not represent sufficient compensation"; revenues have
  not covered the fixed cost of metering/smart devices **[IEA p.160]**.

### 3.3 Box 6.1 – France **[IEA p.160]** **[Historical, 2016]**
* EDF offered differentiated (day/night, seasonal) tariffs in the 1960s.
* The **EJP** tariff (*effacement jour de pointe*), a form of CPP, developed DR
  capacity to **6 GW in 2000**; with liberalisation the capacity **declined to
  3 GW**.
* DR operators entered the C&I market in 2003 and the residential market in
  2007; RTE's 10 MW eligibility threshold kept out residential and SME
  participation.
* 2012: **NEBEF** rules (RTE as sole intermediary for load-shifting bids);
  January 2015: capacity mechanism in which DR becomes fully eligible.

### 3.4 Capacity markets **[IEA pp.160–163]**
* "Capacity markets have been more effective at developing demand response than
  energy markets" **[IEA p.160]**; the most effective solution has been the
  direct participation of **aggregators**, giving a predictable revenue stream
  **[IEA p.160]**.
* Three conditions **[IEA p.161]**: (1) clear definition of DR products and
  transparency of aggregator–consumer contracts; (2) sufficiently high and
  predictable incentives; (3) clear rules on the role, responsibilities and
  duties of aggregators.
* US: PJM since 2007, ISO-NE Forward Capacity Market since June 2010, NYISO
  with four programmes **[IEA p.161]**.

**PJM (Table 6.1)** **[IEA pp.161–163]** **[Historical, 2016]**
* RPM capacity market introduced in 2007, forward commitments three years ahead.
* DR "has reached a potential to cover 6% of the system peak load,
  representing over 1 million end-use consumers" **[IEA p.161]**.
* Emergency vs economic programmes (capacity-only, capacity-and-energy,
  energy-only) **[IEA p.162]**.
* Emergency DR: interruptions at most **10 times per delivery year**, at most
  **6 consecutive hours**, May–September, non-holiday weekdays; in 2012/13
  **8 GW** were activated, ≈ **5 % of PJM's peak** **[IEA p.162]**.
* PJM has no direct interaction with end consumers: the **Curtailment Service
  Provider (aggregator)** identifies opportunities and installs equipment
  **[IEA p.162]**.
* Most DR revenue in PJM comes from capacity mechanisms (Fig. 6.5, 2008–14)
  **[IEA pp.162–163]**.
* May 2014: US Court of Appeals ruling on FERC Order 745 (later overturned by
  the Supreme Court) – an illustration of the need for clear rules **[IEA p.163]**.

**Box 6.2 – Belgium** **[IEA p.163]** **[Historical, 2016]**
* Winter 2014/15 shortage risk: estimated gap ≈ **1.2 GW**.
* Strategic reserve open to generation and DR (minimum **50 MW** from DR).
* Tender: **850 MW** contracted, of which **100 MW of DR**; most of it provided by
  **an aggregator allied with around 50 Belgian companies**.

### 3.5 Balancing and ancillary services **[IEA pp.163–164]**
* Four product types: **regulation** (automatic generation control),
  **spinning reserves** (within 10 min), **non-spinning reserves** (within
  10 min), **supplemental reserves** (within 30 min) **[IEA p.164]**.
* DR for ancillary services needs short notification, speed and accurate
  measurement; the only practical route is to dispatch DR as a generation asset
  **[IEA p.164]**.
* Aggregation helps DR reach a meaningful scale; real-time metering
  requirements can undermine the business case of operators with many small
  customers **[IEA p.164]**.

> **[Our design]** Our no-wire platform targets *day-ahead notified* events
> (hours of notice), consistent with CPP/PTR. Seconds-to-minutes ancillary
> services require automation and are **out of scope**; this is stated as a
> limitation.

### 3.6 Implementation challenges **[IEA pp.164–167]**
* **Aggregators** add many small DR opportunities into products for wholesale
  markets; they have no physical grid connection and need data access, data
  management and real-time metering **[IEA pp.164–165]**.
* **Baseline** = "the electricity that would have been consumed in the instance
  that demand response had not been activated"; needed to *estimate potential*
  and to *assess performance in retrospect* **[IEA p.165]**.
* Methods (Fig. 6.6, based on RTE 2014): meter before/after; baseline on
  declared consumption; statistical method using similar load; baseline on past
  consumption **[IEA pp.165–166]**.
* Simple methods can over/under-estimate DR and invite gaming – the **Baltimore
  baseball stadium** example (lights turned on in daytime to inflate the
  baseline) **[IEA p.165]**.
* The choice is a "trade-off between the accuracy of the calculation, the
  availability of data and … the simplicity of the method" **[IEA p.165]**.
* Aggregators manage portfolios so that aggregate activation can be met "with a
  high degree of confidence" **[IEA p.166]**.
* **Remuneration**: reference should be wholesale prices, but early-stage costs
  may not be covered; risk of subsidies **[IEA p.166]**.
* **Double payment**: a consumer on a fixed retail price who resells avoided
  energy at the peak price gains twice **[IEA p.166]**; the supplier must be
  compensated, at a price below the marginal price (Chao, 2009) **[IEA p.167]**.

> **[Our design] – baselines.** We implement two of the IEA families:
> (1) *past consumption*: average (or "high 5 of 10") of the same hour on the
> 10 previous comparable days, event days excluded, with an optional same-day
> adjustment capped at ±20 % to limit gaming; (2) *similar group*: a control
> group factor. Because our data are simulated, the true counterfactual is known
> and the platform **measures the baseline error**: on hot event days the
> unadjusted baseline under-estimated consumption (≈ −6.5 % to −7.3 % in our demo
> run) and the adjusted one reduced the bias to a few percent. This reproduces,
> on our data, the accuracy-vs-simplicity trade-off of **[IEA p.165]**.

## 4. Section 6.3 – Dynamic pricing **[IEA pp.167–170]**

* Dynamic pricing is "a straightforward way of enabling demand response from
  small consumers"; a flat tariff provides no signal and "will become less
  suitable in a decarbonised system" **[IEA p.167]**.
* Definition: retail prices that pass through at least part of wholesale price
  volatility; **real-time pricing** = wholesale prices passed through, billed on
  metered hourly consumption **[IEA p.167]**.
* **ToU** pricing (pre-set periods, e.g. peak/off-peak) "poorly reflects" the
  variations driven by wind and solar and differences across seasons
  **[IEA pp.167–168]**.
* **RTP** is "the purest way to provide a price signal", but often thought too
  complex for small consumers; it is the default option for small consumers in
  Spain **[IEA p.168]**.
* Suppliers usually rely on simplified structures such as **CPP**: a top-up
  rate for the few days with the highest wholesale prices, limited in number and
  duration, notified "several hours in advance"; opt-in or default with opt-out
  **[IEA p.168]**.
* **DTE Energy (Fig. 6.7)**: in CPP events the tariff can pass from
  USD 0.12/kWh to USD 1/kWh; "Dynamic prices need to be ten times higher than
  normal prices to trigger a reaction"; occurrences limited to 20 per year
  **[IEA p.168]** **[Historical, 2016]**.
* **Peak-time rebate** is "a variant of CPP" remunerating load reductions during
  peak periods (Xcel Energy, Colorado, Fig. 6.8); it depends on a baseline, hence
  uncertainty **[IEA p.169]**.
* "Even if fewer than 20% of customers opt for dynamic pricing, this would reap
  most of the benefits of demand response" (Borenstein, 2011) **[IEA p.169]**.

### Why dynamic pricing develops slowly **[IEA pp.169–170]**
* Low wholesale volatility, few extreme or negative prices, network tariffs that
  do not allow dynamic prices **[IEA p.169]**.
* Examples of rare spikes: France, February 2012, EUR 2 000/MWh for two hours;
  PJM, USD 3 000/MWh during the 2014 polar vortex **[IEA p.169]** **[Historical]**.
* At USD 10 000/MWh a residential consumer would save USD 10 by shifting 1 kW for
  one hour **[IEA p.170]**.
* Germany 2012: negative day-ahead prices for 56 hours over 15 days and
  41 hours over 10 days intraday **[IEA p.170]** **[Historical]**.
* Customers need predictability of extreme-price episodes; suppliers can smooth
  variability and offer a predictable number of reduction hours **[IEA p.170]**.
* Wholesale electricity "typically represents less than 50% of the final
  electricity bill", which dilutes the price differential **[IEA p.170]**.
* Paradox: vertically integrated utilities can allocate network costs more
  flexibly and implement DR more easily **[IEA p.170]**.

> **[Our design] – tariffs.** Module F implements Flat, ToU, CPP, PTR and RTP
> with *illustrative* prices (EUR). The CPP critical price (1.00 €/kWh against
> ~0.18–0.20 €/kWh normally) follows the order of magnitude of the DTE example;
> the RTP price = synthetic wholesale price + a fixed adder representing network
> and retail components, so that the energy component is below half of the
> price, consistent with **[IEA p.170]**. The simulator also shows the
> **PTR "free-rider" rebate** paid without any behaviour change because of
> baseline noise – the baseline issue of **[IEA p.169]**.

## 5. Conclusion of the chapter **[IEA p.171]**
* DR supports the integration of wind and solar and empowers consumers.
* Final consumers should be able to react to wholesale prices, directly or via
  suppliers: "the implementation of dynamic pricing should be encouraged".
* DR in capacity markets provided revenue certainty to aggregators but raised
  complex regulatory issues.
* "Consumer rights and protection should also be carefully assessed in order to
  build trust … from the consumer, who will be the decisive actor".

## 6. What the chapter does **not** provide **[Not in source]**
* No data on behavioural ("no-wire") DR effects (e.g. response rates to
  information-only messages) – our participation probabilities are therefore
  **illustrative assumptions**, documented as such.
* No clustering/segmentation methodology for DR targeting (taken from data-science
  practice, see the technical report).
* No grid emission factor; no Tunisian (or any national) retail tariff values.
* No quantitative evaluation of in-home displays or chat interfaces.
* No figures after 2015; any current-market statement would need a newer source.

## 7. Mapping concepts → implementation

| IEA concept (page) | Platform module / feature |
|---|---|
| Hourly smart-meter data, analytical software (p.157–158) | Module A: data pipeline, validation, cleaning, analytics |
| Industrial / services / residential levels (p.154) | Customer categories and category-specific rules |
| Peak shaving / valley filling / ramp reduction (p.155) | Campaign objectives; impact KPIs |
| DR ≠ efficiency (p.156) | Separate *shifted* vs *avoided* energy everywhere |
| Consumer engagement challenge (p.153) | Module E: IHD, portal, chat; targeted notifications |
| Opt-in consent, privacy (p.158) | `consent_dr_programs` respected by targeting; data minimisation |
| Retailers aggregating small consumers (p.159) | The platform plays the retailer/aggregator role for a portfolio |
| Aggregator portfolio confidence (p.166) | Targeting ranks by expected kW × participation probability |
| Baseline methods & gaming (pp.165–166) | `baseline.py` (comparable days, high-X-of-Y, adjustment cap, control group), M&V view |
| Dynamic pricing: ToU, CPP, PTR, RTP (pp.167–169) | Module F tariff simulator |
| Wholesale < 50 % of bill (p.170) | RTP = wholesale + fixed adder; utility vs consumer benefits separated |
| Consumer trust (p.171) | Transparent explanations, assumptions shown in every recommendation |
