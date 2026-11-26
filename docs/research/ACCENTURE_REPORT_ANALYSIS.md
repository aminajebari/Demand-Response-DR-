# Analysis of Accenture – *The New Energy Consumer: Unleashing Business Value in a Digital World*

**Source.** Accenture (2015), *The New Energy Consumer: Unleashing Business Value
in a Digital World*, New Energy Consumer research program, 52 pages (©2015;
printed page numbers = PDF page numbers).

**Role in our project.** Complementary reference for the *digital* side of the
platform: digital energy platforms, consumer segmentation and engagement,
personalised services and communication channels. The IEA report remains the
primary technical reference for Demand Response itself.

**Conventions.** **[ACC p.N]** = statement from the report, page N. **[Our design]**
= our implementation choice. **[Not in source]** = not covered by the report.
**[Survey 2015]** = survey result from 2015 (historical, not a current statistic).

**Methodology of the survey behind the statistics** **[ACC p.49]**: online
questionnaire-led interviews conducted by Harris Interactive, **11,298 interviews
in 21 countries**; maximum margin of error ±1 point on the total sample, ±4.5
points at country level. The statistics below are therefore *stated consumer
preferences and attitudes* in 2015, not observed behaviour.

---

## 1. Four forces shaping the energy marketplace **[ACC pp.4–12]**
1. **Connected everything** – connected devices and sensors give new insights
   into consumer habits; consumers expect "choice, control and convenience"
   **[ACC p.5]**.
2. **Personalized energy** – prosumers (solar, EVs, storage), microgrids; the
   share of utility executives expecting microgrid growth rose from 35 % (2013)
   to 66 % (2014), while two-thirds of consumers do not know what a microgrid is
   **[ACC p.6]** **[Survey]**.
3. **Asymmetric competition** – digital retailers (e.g. Powershop, Bounce
   Energy), telecom and tech companies compete for the customer relationship
   **[ACC pp.8–9]**.
4. **Shifting regulatory frameworks** – retail liberalisation, New York REV,
   performance-based regulation, network-pricing reforms **[ACC pp.10–12]**.

## 2. The value of the digitally engaged consumer **[ACC pp.15–17]** **[Survey 2015]**
* Only **44 %** of consumers were digitally engaged (interacted through digital
  channels in the past year) **[ACC p.15]**.
* Digital vs non-digital consumers **[ACC pp.15–16]**:

| Indicator | Digital | Non-digital |
|---|---|---|
| Trust provider to help optimise consumption | 41 % | 31 % |
| Satisfied with provider | 69 % | 55 % |
| Would recommend provider | 42 % | 13 % |
| Would participate in an energy management program | 80 % | 59 % |
| Would sign up for automated home energy management | 70 % | 48 % |
| Likelihood to share personal/usage data | ≈ 1.5× | 1× |

* Trust in utilities to inform about optimising consumption: 28 % in competitive
  vs 44 % in regulated markets **[ACC p.17]**.
* Trust drivers: correct bill (92 %), reliable delivery (91 %), clear and
  easy-to-understand pricing (91 %) **[ACC p.17]**.

> **[Our design]** These attitudes motivate a *digital-first* engagement module
> (Module E) and transparent explanations ("clear and easy-to-understand pricing
> information"): each recommendation shows the detected problem, the action, the
> numbers, the assumptions and a plain-language explanation. **[Not in source]**:
> the report gives no evidence that digital engagement *causes* larger load
> reductions; our participation probabilities are illustrative assumptions.

## 3. Digital trust, privacy and data **[ACC pp.18–20]**
* Four keys to digital trust: **security, accountability, privacy/data control,
  benefit/value** (Fig. 6) **[ACC p.18]**.
* Smart-meter data "often provides unprecedented insight into consumers'
  personal lives" (e.g. number of people at home) **[ACC p.19]**.
* 65 % of consumers are confident their provider protects their data
  **[ACC p.19]** **[Survey]**; 76 % of digital vs 57 % of non-digital users have
  confidence, 73 % vs 51 % would allow sharing with third parties, "primarily
  with permission" **[ACC p.20]** **[Survey]**.
* Consumer-controlled sharing example: SDG&E **Green Button Connect My Data**
  **[ACC p.20]**.

> **[Our design]** Data minimisation (pseudonymous IDs, no personal data), opt-in
> flag, per-campaign/per-customer notifications only, and an explicit privacy
> answer in the chat assistant. Mapped to Accenture's four keys: *security* →
> API key, validation, headers; *accountability* → development log, documented
> assumptions; *privacy/data control* → opt-in, minimisation; *benefit/value* →
> savings and recommendations shown to the customer.

## 4. Service design and channels **[ACC pp.21–27]**
* Service design: holistic view of the situation, context, business objectives
  and consumer behaviour; experiences that are "simple, innovative and
  empowering" **[ACC p.21]**.
* 41 % of consumers find the digital experience with their energy provider more
  difficult than with other providers **[ACC p.21]** **[Survey]**.
* A human + automation digital-assistant pilot (telecom) resolved more than 80 %
  of inquiries online **[ACC pp.21–22]**.
* **Powershop** (NZ): smartphone app where customers monitor consumption and
  are "notified when a consumption spike occurs" **[ACC p.23]**.
* Mobile: 60 % would use a simple and intuitive mobile app; bill display, outage
  information and energy-usage information top expectations; 42 % routinely
  delete or stop using apps after a few tries **[ACC pp.24–25]** **[Survey]**.
  Among reasons for abandoning an app is that it "sent you too many
  notifications" (Fig. 11) **[ACC p.25]**.
* Consumers expect a personalised experience "that helps them in some way"
  **[ACC p.25]**; "personalized energy-efficiency tips with rewards and/or points"
  appear in the list of expected app features (Fig. 12) **[ACC p.26]**.
* Social media is expected to grow as an engagement channel **[ACC p.27]**.

> **[Our design]** Three simulated channels (in-home display, web portal, chat)
> show only *targeted* information; notifications are created only for customers
> selected by a campaign — never broadcast — which answers the "too many
> notifications" dissatisfier. Social media is **not** implemented (scope).

## 5. Extending the value proposition **[ACC pp.28–35]**
* Consumer interest in energy-related products and services increased (Fig. 14),
  e.g. home energy audits/consultations to identify savings (61 % interested)
  **[ACC p.29]** **[Survey]**.
* EVs: 42 % interested in a home solution that "automatically charges the EV
  during times of the day when electricity is cheapest" **[ACC p.34]**
  **[Survey]**.

> **[Our design]** Our "no-wire" version of that idea: the EV recommendation asks
> the customer to use the **existing timer** of the car or charger to start after
> 23:00, with no new device.

## 6. The digital energy platform (r)evolution **[ACC pp.36–43]**
* Energy providers can provide "real-time (or near-real-time) demand-response
  services to consumers through a platform that leverages smart meter and other
  data" **[ACC p.39]**.
* 93 % of consumers would like to learn more about smart-meter functionalities,
  citing "personalized advice on actions, products and services to reduce bills"
  and "early notifications when the bill may be higher than normal" **[ACC p.39]**
  (from Accenture's earlier *New Energy Consumer Handbook*).
* Platform types **[ACC pp.40–42]**: data and information services (e.g.
  mytruecost tariff comparison using smart-meter history; Energy Vikings);
  home management services (incl. demand-response programs); **energy
  aggregator** (Flexitricity, a UK "virtual power station" offering reductions of
  many small sites to National Grid); energy marketplace; customer service
  platforms; energy solutions optimiser; digital transactional processing (Simple
  Energy with personalised recommendations).
* Platform characteristics **[ACC p.41]**: **choice, level, open, standardized**
  (Green Button), **networked, secure**.
* Platforms should be based on APIs; DevOps and Agile accelerate delivery
  **[ACC pp.42–43]**.

> **[Our design]** Our platform combines three of these types: *data and
> information services* (analytics, tariff comparison based on the customer's own
> history, like mytruecost), *home management services / DR programme* (targeted
> recommendations and campaigns) and the *aggregator* view (portfolio peak and
> segment-level impact). It is API-first (FastAPI + OpenAPI), secure by design
> and uses standard formats (CSV import of hourly readings).

## 7. Strategic imperatives **[ACC pp.45–47]**
Build "digital DNA"; deliver effortless experiences; architect resilient
platforms; **drive analytics-powered insights**; innovate at speed; strengthen
strategic partnerships.

## 8. Segmentation in the report
The report segments consumers by **digital engagement** (digital vs non-digital),
**market type** (competitive vs regulated) and **demographics** (age, income,
urban/rural) **[ACC pp.15–17, 21, 32, 49]**.
**[Not in source]**: it does not describe load-profile clustering. Our K-Means
segmentation on smart-meter features is therefore our own method, inspired by
the report's call for "analytics-powered insights" **[ACC p.47]**.

## 9. Mapping to the implementation

| Accenture concept | Platform feature |
|---|---|
| Digital engagement drives trust & participation (pp.15–16) | Module E digital channels |
| Clear pricing information builds trust (p.17) | Tariff simulator with explanations; savings per action |
| Four keys to digital trust (p.18) | Security & governance measures; consent; transparency |
| Notify consumption spikes (p.23) / early bill notifications (p.39) | IHD peak warning, campaign notifications |
| Avoid notification overload (p.25) | Targeting: only selected customers, one message per campaign |
| Personalised tips (pp.25–26, 39) | Rule-based recommendation engine with personal numbers |
| Data & information services, tariff comparison on own history (p.40) | Portal tariff comparison based on the customer's meter data |
| Aggregator platform (p.40) | Portfolio-level campaign and impact evaluation |
| API-based, secure platforms (pp.41–42) | FastAPI REST API, OpenAPI docs, API key |
| Analytics-powered insights (p.47) | Clustering, flexibility estimation, baselines |
