# Sustainability (T136)

How Open Process Design stays free for students and what it costs to run. Prices checked on 6 Dec 2026; check them again before paying for anything.

## Principles
- **The core stays serverless.** Components, property methods, the flowsheet, the reference engine, results, reports, share links and assignments run in the browser (D011, D051, D052). Nobody needs an account, and the site works if every paid service stops.
- **Paid services are optional add-ons.** Today that is only the DWSIM reference engine in the web app (T93). If money runs out, the app falls back to the in-browser engine.
- **No ads, no tracking, no paywall** for students or instructors.

## Running costs

| Item | Provider | Cost | Status |
|---|---|---|---|
| Web app hosting | GitHub Pages | free for public repositories | in use |
| CI, DWSIM shadow tests | GitHub Actions | free for public repositories | in use (D039) |
| Pyodide and Python wheels | jsDelivr CDN | free | in use |
| DWSIM engine host (T93) | Oracle Cloud Always Free, Ampere A1 | free; Oracle may reclaim idle instances, and A1 capacity is often unavailable | planned first choice (D036) |
| DWSIM engine host, paid fallback | Hetzner Cloud CAX11 (2 vCPU Arm, 4 GB RAM) | €5.99/month excl. VAT and IPv4, for orders from 15 Jun 2026 | fallback |
| DWSIM engine host, more headroom | Hetzner Cloud CAX21 (4 vCPU Arm, 8 GB RAM) | €10.49/month excl. VAT and IPv4 | if classes run it at the same time |
| Own domain (optional) | any registrar | about €10–15/year | not needed; github.io works |

**Sizing:** the DWSIM MCP server asks for 4 GB RAM (8 GB recommended) and used about 200 MB after a flash solve on a GitHub runner (D036, D039). A CAX11 matches the minimum and is enough for one class trying it. CAX21 is the safe choice for a whole course at once.

**Estimate:** €0 per year with Oracle Always Free. With the paid fallback it is about €72–126 per year before VAT and IPv4 (CAX11–CAX21), plus an optional domain. Source: [Hetzner price adjustment](https://docs.hetzner.com/general/infrastructure-and-availability/price-adjustment/).

## Funding sources
1. **Department or university support.** Use a university VM, or have the department pay the host cost, or simply adopt the tool in a course. A request template is below.
2. **GitHub Sponsors.** Available to individuals in Turkey. Sponsorships from personal accounts have no fees; organization sponsors pay up to 6 % ([GitHub docs](https://docs.github.com/en/sponsors/getting-started-with-github-sponsors/about-github-sponsors)).
3. **Grants** later (e.g. open-source or education programmes), once there is usage data from courses.

### GitHub Sponsors: setup (maintainer only)
Only the maintainer can do this; agents never handle payment or tax details.
1. Open <https://github.com/sponsors>, choose **Join the waitlist / Get sponsored** for the personal account (simplest; an organization profile for `open-processdesign` can follow later).
2. Fill in the profile: short bio, the text below, and two-factor authentication. Connect a payout method (Stripe or bank) and the tax form (W-8BEN for individuals outside the US).
3. Suggested tiers (monthly): **$3** "Coffee" (thanks in the README), **$10** "Supporter" (name in the README), **$50** "Lab or department" (logo or name in the README and the user guide). One-time sponsorships on.
4. After GitHub approves the profile, tell an agent: it adds `.github/FUNDING.yml` (below) so the repository shows a **Sponsor** button, and a "Support the project" section in the README.

```yaml
# .github/FUNDING.yml (add only after the Sponsors profile is approved)
github: [Hepgulsunn]
```

Profile text (English):
> Open Process Design is a free, open-source, web-based process simulator for chemical engineering students. It runs in the browser with no account, shows every calculation step by step, and lets instructors hand out checked assignments. Sponsorship pays for the optional DWSIM engine server (about €6–11 a month) and keeps the project independent. Thank you!

## Department support: request template

**English**

> Subject: Request for support: free process simulator for our ChemE courses
>
> Dear Prof. …,
>
> I am developing Open Process Design (https://open-processdesign.github.io/simulator/), a free, open-source process simulator that runs in the browser. Students can build and solve flowsheets without installing anything, see each calculation step by step (for example the Rachford–Rice flash), and export reports. Instructors can hand out assignments that check results within a tolerance without revealing the answers. It is validated against published cases (HDA, cumene, DME; docs/VALIDATION.md).
>
> The core is free to run. An optional server for the DWSIM engine costs about €6–11 a month. I would be grateful for any of the following: (1) trying it in a course or lab, (2) a small university virtual machine (2–4 CPU cores, 4–8 GB RAM, Linux, Docker), or (3) covering the server cost of about €130 a year. The department would be acknowledged in the README and user guide.
>
> Kind regards, …

**Türkçe**

> Konu: Ders desteği talebi: KM dersleri için ücretsiz proses simülatörü
>
> Sayın Prof. Dr. …,
>
> Tarayıcıda çalışan, ücretsiz ve açık kaynak bir proses simülatörü olan Open Process Design'ı (https://open-processdesign.github.io/simulator/) geliştiriyorum. Öğrenciler kurulum yapmadan akış şeması kurup çözebiliyor, her hesabı adım adım görebiliyor (ör. Rachford–Rice flaş hesabı) ve rapor alabiliyor. Hocalar, cevabı göstermeden sonuçları tolerans içinde kontrol eden ödevler verebiliyor. Yayımlanmış vakalara karşı doğrulandı (HDA, kümen, DME; docs/VALIDATION.md).
>
> Çekirdek kısmın işletme maliyeti yoktur. İsteğe bağlı DWSIM motoru sunucusu ayda yaklaşık 6–11 €'dur. Şunlardan herhangi biri için minnettar olurum: (1) bir derste veya laboratuvarda denenmesi, (2) küçük bir üniversite sanal makinesi (2–4 çekirdek, 4–8 GB RAM, Linux, Docker) veya (3) yılda yaklaşık 130 €'luk sunucu masrafının karşılanması. Bölüme README'de ve kullanım kılavuzunda teşekkür edilecektir.
>
> Saygılarımla, …
