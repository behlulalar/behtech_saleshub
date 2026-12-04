import { useEffect, useState } from 'react';
import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  ChevronDown,
  CircleDollarSign,
  ClipboardList,
  Globe,
  LayoutDashboard,
  Shield,
  Sparkles,
  Tags,
  Users,
} from 'lucide-react';
import BrandLogo from './BrandLogo';
import { CountUp, Reveal } from './Reveal';
import LocaleToggle from './LocaleToggle';
import { landingCopy } from '../i18n/landing';
import { useLocale } from '../i18n/locale';
import { SITE_URL } from '../seo/config';

interface Props {
  onLogin: () => void;
  onRegister: () => void;
}

const featureIcons = [
  LayoutDashboard,
  Tags,
  BarChart3,
  CircleDollarSign,
  ClipboardList,
  Sparkles,
];

export default function LandingPage({ onLogin, onRegister }: Props) {
  const { locale } = useLocale();
  const t = landingCopy[locale];
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  useEffect(() => {
    document.body.classList.add('landing-scroll');
    return () => document.body.classList.remove('landing-scroll');
  }, []);

  useEffect(() => {
    const script = document.createElement('script');
    script.type = 'application/ld+json';
    script.setAttribute('data-seo-id', 'faq');
    script.textContent = JSON.stringify({
      '@context': 'https://schema.org',
      '@type': 'FAQPage',
      mainEntity: t.faq.items.map((item) => ({
        '@type': 'Question',
        name: item.question,
        acceptedAnswer: {
          '@type': 'Answer',
          text: item.answer,
        },
      })),
    });
    document.head.appendChild(script);

    return () => {
      document.head.querySelector('script[data-seo-id="faq"]')?.remove();
    };
  }, [locale, t.faq.items]);

  const scrollTo = (id: string) => {
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' });
  };

  return (
    <div className="min-h-screen overflow-y-auto bg-[#fafbff] text-surface-900">
      <div className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="absolute -left-32 top-0 h-96 w-96 rounded-full bg-brand-200/40 blur-3xl blob-drift" />
        <div className="absolute right-0 top-32 h-[28rem] w-[28rem] rounded-full bg-brand-500/10 blur-3xl blob-drift [animation-delay:-6s]" />
        <div className="absolute bottom-0 left-1/3 h-72 w-72 rounded-full bg-indigo-200/30 blur-3xl" />
      </div>

      <header className="app-topbar sticky top-0 z-40 bg-white/80 backdrop-blur-lg">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <BrandLogo className="h-11" />
          <nav className="hidden items-center gap-6 text-sm font-medium text-surface-800/70 md:flex">
            <button type="button" onClick={() => scrollTo('features')} className="hover:text-brand-500">
              {t.nav.features}
            </button>
            <button type="button" onClick={() => scrollTo('workflow')} className="hover:text-brand-500">
              {t.nav.workflow}
            </button>
            <button type="button" onClick={() => scrollTo('roles')} className="hover:text-brand-500">
              {t.nav.roles}
            </button>
            <button type="button" onClick={() => scrollTo('faq')} className="hover:text-brand-500">
              {t.nav.faq}
            </button>
          </nav>
          <div className="flex items-center gap-2 sm:gap-3">
            <LocaleToggle />
            <button type="button" onClick={onLogin} className="btn-secondary hidden py-2 sm:inline-flex">
              {t.nav.login}
            </button>
            <button type="button" onClick={onRegister} className="btn-primary py-2">
              {t.nav.register}
            </button>
          </div>
        </div>
      </header>

      <main className="relative">
        <section className="mx-auto max-w-6xl px-4 pb-14 pt-12 sm:px-6 sm:pt-16">
          <div className="grid items-center gap-10 lg:grid-cols-[1fr_1.15fr]">
            <div className="hero-in">
              <span className="eyebrow inline-flex items-center gap-2">
                <Sparkles size={14} />
                {t.hero.badge}
              </span>
              <h1 className="mt-5 text-4xl font-bold leading-[1.08] tracking-tight sm:text-5xl lg:text-[3.5rem]">
                {t.hero.title}{' '}
                <span className="bg-brand-gradient-h bg-clip-text text-transparent">{t.hero.highlight}</span>
              </h1>
              <p className="mt-5 max-w-xl text-base leading-relaxed text-surface-800/65 sm:text-lg">
                {t.hero.subtitle}
              </p>
              <div className="mt-8 flex flex-wrap gap-3">
                <button type="button" onClick={onRegister} className="btn-primary px-6 py-3 text-base">
                  {t.hero.ctaPrimary}
                  <ArrowRight size={18} />
                </button>
                <button type="button" onClick={onLogin} className="btn-secondary px-6 py-3 text-base">
                  {t.hero.ctaSecondary}
                </button>
              </div>
            </div>

            <div className="relative">
              <div className="absolute -inset-3 rounded-[2rem] bg-brand-500/10 blur-2xl" />
              <div className="relative float-slow overflow-hidden rounded-2xl border border-surface-200 bg-white shadow-xl shadow-brand-500/10">
                <div className="flex items-center justify-between bg-brand-gradient-h px-5 py-3.5 text-sm font-semibold text-white">
                  <span>{t.hero.productName}</span>
                  <span className="flex gap-1.5">
                    <i className="h-2 w-2 rounded-full bg-white/40" />
                    <i className="h-2 w-2 rounded-full bg-white/40" />
                    <i className="h-2 w-2 rounded-full bg-white/70" />
                  </span>
                </div>
                <div className="grid grid-cols-4 divide-x divide-surface-100 border-b border-surface-100">
                  {[
                    { n: 24, l: 'Aktif' },
                    { n: 12, l: 'Demo' },
                    { n: 8, l: 'Müşteri' },
                    { n: 3, l: 'Talep' },
                  ].map((stat) => (
                    <div key={stat.l} className="px-4 py-4">
                      <p className="kpi-number text-3xl font-bold leading-none"><CountUp to={stat.n} /></p>
                      <p className="mt-1.5 text-xs text-surface-800/55">{stat.l}</p>
                    </div>
                  ))}
                </div>
                <div className="grid sm:grid-cols-[1.4fr_1fr]">
                  <div className="px-5 pt-1 sm:border-r sm:border-surface-100">
                    {[
                      { label: 'Zephyr Labs', status: 'Demo Gönderildi', color: 'bg-sky-100 text-sky-800' },
                      { label: 'Glow Beauty Studio', status: 'Görüşme', color: 'bg-brand-50 text-brand-700' },
                      { label: 'Urban Barber', status: 'Yeni', color: 'bg-surface-100 text-surface-800' },
                      { label: 'Klasik Makas', status: 'Müşteri', color: 'bg-emerald-100 text-emerald-800' },
                    ].map((item, index) => (
                      <div
                        key={item.label}
                        className={`flex items-center justify-between gap-3 py-3 ${index > 0 ? 'border-t border-surface-100' : ''}`}
                      >
                        <div className="flex min-w-0 items-center gap-3">
                          <div className="lead-avatar !h-9 !w-9 !text-xs">
                            {item.label.split(' ').slice(0, 2).map((w) => w[0]).join('')}
                          </div>
                          <div className="min-w-0">
                            <p className="truncate text-sm font-semibold">{item.label}</p>
                            <p className="text-xs text-surface-800/55">İstanbul · Orta</p>
                          </div>
                        </div>
                        <span className={`shrink-0 rounded-full px-2.5 py-1 text-[11px] font-semibold ${item.color}`}>
                          {item.status}
                        </span>
                      </div>
                    ))}
                  </div>
                  <div className="space-y-3 px-5 py-4">
                    <p className="eyebrow">{locale === 'tr' ? 'Satış hunisi' : 'Sales funnel'}</p>
                    {[
                      { l: locale === 'tr' ? 'Yeni' : 'New', w: '100%' },
                      { l: 'Demo', w: '62%' },
                      { l: locale === 'tr' ? 'Teklif' : 'Offer', w: '38%' },
                      { l: locale === 'tr' ? 'Müşteri' : 'Won', w: '24%' },
                    ].map((bar) => (
                      <div key={bar.l}>
                        <div className="mb-1 flex justify-between text-[11px] text-surface-800/60">
                          <span>{bar.l}</span>
                          <span>{bar.w}</span>
                        </div>
                        <div className="h-2 rounded-full bg-surface-100">
                          <div className="h-2 rounded-full bg-brand-gradient-h bar-grow" style={{ width: bar.w }} />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-4 pb-16 sm:px-6">
          <Reveal className="grid grid-cols-2 gap-x-8 gap-y-8 rounded-2xl border border-surface-200 bg-white px-8 py-8 shadow-sm md:grid-cols-4 md:divide-x md:divide-surface-100">
            {(locale === 'tr'
              ? [['6+', 'Hazır modül', 'Dashboard, huni, gelir, analiz'], ['2', 'Rol', 'Sahip ve personel yetkileri'], ['1', 'Panel', 'Lead, görev ve gelir tek yerde'], ['TR · EN', 'Dil', 'Çift dil desteği']]
              : [['6+', 'Modules', 'Dashboard, funnel, revenue, analytics'], ['2', 'Roles', 'Owner and staff permissions'], ['1', 'Panel', 'Leads, tasks and revenue together'], ['TR · EN', 'Languages', 'Bilingual interface']]
            ).map(([big, label, small]) => (
              <div key={label} className="md:pl-8 md:first:pl-0">
                <p className="eyebrow">{label}</p>
                <p className="kpi-number mt-2 text-4xl font-bold leading-none">{big}</p>
                <p className="mt-2 text-xs leading-relaxed text-surface-800/60">{small}</p>
              </div>
            ))}
          </Reveal>
        </section>

        <section id="features" className="border-y border-surface-200/80 bg-white py-16">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <Reveal className="max-w-2xl">
              <p className="eyebrow">{t.nav.features}</p>
              <h2 className="mt-3 text-3xl font-bold tracking-tight sm:text-4xl">{t.features.title}</h2>
              <p className="mt-3 text-surface-800/60">{t.features.subtitle}</p>
              <div className="mt-6 h-0.5 w-40 bg-gradient-to-r from-black via-brand-500 to-transparent" />
            </Reveal>
            <div className="mt-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {t.features.items.map((feature, index) => {
                const Icon = featureIcons[index] || Sparkles;
                return (
                  <Reveal key={feature.title} delay={(index % 3) * 90}>
                  <article
                    className="h-full group rounded-2xl border border-surface-200 border-t-2 border-t-brand-500/70 bg-[#fafbff] p-6 transition hover:-translate-y-0.5 hover:shadow-lg hover:shadow-brand-500/10"
                  >
                    <div className="mb-4 flex items-center gap-3 text-brand-500">
                      <Icon size={22} />
                      <span className="kpi-number text-sm font-bold">{String(index + 1).padStart(2, '0')}</span>
                    </div>
                    <h3 className="text-lg font-semibold">{feature.title}</h3>
                    <p className="mt-2 text-sm leading-relaxed text-surface-800/65">{feature.description}</p>
                  </article>
                  </Reveal>
                );
              })}
            </div>
          </div>
        </section>

        <section id="workflow" className="py-16">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <Reveal className="max-w-2xl">
              <p className="eyebrow">{t.nav.workflow}</p>
              <h2 className="mt-3 text-3xl font-bold tracking-tight sm:text-4xl">{t.workflow.title}</h2>
              <p className="mt-3 text-surface-800/60">{t.workflow.subtitle}</p>
              <div className="mt-6 h-0.5 w-40 bg-gradient-to-r from-black via-brand-500 to-transparent" />
            </Reveal>
            <div className="mt-12 grid gap-6 md:grid-cols-3">
              {t.workflow.steps.map((step, index) => (
                <Reveal key={step.title} delay={index * 120} className="h-full">
                <div className="relative h-full rounded-2xl border border-surface-200 border-t-2 border-t-brand-500/70 bg-white p-6 shadow-sm">
                  <span className="kpi-number text-5xl font-bold leading-none">
                    {String(index + 1).padStart(2, '0')}
                  </span>
                  <h3 className="mt-4 text-lg font-semibold">{step.title}</h3>
                  <p className="mt-2 text-sm text-surface-800/65">{step.description}</p>
                </div>
                </Reveal>
              ))}
            </div>
          </div>
        </section>

        <section id="roles" className="border-y border-surface-200/80 bg-white py-16">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <Reveal className="max-w-2xl">
              <p className="eyebrow">{t.nav.roles}</p>
              <h2 className="mt-3 text-3xl font-bold tracking-tight sm:text-4xl">{t.roles.title}</h2>
              <p className="mt-3 text-surface-800/60">{t.roles.subtitle}</p>
              <div className="mt-6 h-0.5 w-40 bg-gradient-to-r from-black via-brand-500 to-transparent" />
            </Reveal>
            <div className="mt-12 grid gap-6 md:grid-cols-2">
              {[
                { key: 'owner' as const, icon: Shield, accent: 'from-brand-900 to-brand-500' },
                { key: 'employee' as const, icon: Users, accent: 'from-brand-800 to-brand-400' },
              ].map(({ key, icon: Icon, accent }, i) => (
                <Reveal key={key} delay={i * 120} className="h-full">
                <div className="card h-full overflow-hidden">
                  <div className={`bg-gradient-to-r ${accent} px-6 py-5 text-white`}>
                    <Icon size={24} className="mb-2 opacity-90" />
                    <h3 className="text-xl font-semibold">{t.roles[key].title}</h3>
                  </div>
                  <ul className="space-y-3 p-6">
                    {t.roles[key].items.map((item) => (
                      <li key={item} className="flex items-start gap-2 text-sm text-surface-800/75">
                        <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-emerald-500" />
                        {item}
                      </li>
                    ))}
                  </ul>
                </div>
                </Reveal>
              ))}
            </div>
          </div>
        </section>

        <section id="faq" className="py-16">
          <div className="mx-auto max-w-3xl px-4 sm:px-6">
            <Reveal className="max-w-2xl">
              <p className="eyebrow">{t.nav.faq}</p>
              <h2 className="mt-3 text-3xl font-bold tracking-tight sm:text-4xl">{t.faq.title}</h2>
              <p className="mt-3 text-surface-800/60">{t.faq.subtitle}</p>
              <div className="mt-6 h-0.5 w-40 bg-gradient-to-r from-black via-brand-500 to-transparent" />
            </Reveal>
            <div className="mt-10 space-y-3">
              {t.faq.items.map((item, index) => {
                const isOpen = openFaq === index;

                return (
                  <article
                    key={item.question}
                    className="overflow-hidden rounded-2xl border border-surface-200 bg-white transition hover:border-brand-200"
                    itemScope
                    itemProp="mainEntity"
                    itemType="https://schema.org/Question"
                  >
                    <button
                      type="button"
                      id={`faq-question-${index}`}
                      aria-expanded={isOpen}
                      aria-controls={`faq-answer-${index}`}
                      onClick={() => setOpenFaq(isOpen ? null : index)}
                      className="flex w-full items-start justify-between gap-4 px-5 py-4 text-left"
                    >
                      <span className="text-base font-semibold text-surface-900" itemProp="name">
                        {item.question}
                      </span>
                      <ChevronDown
                        size={20}
                        className={`mt-0.5 shrink-0 text-surface-800/45 transition-transform ${isOpen ? 'rotate-180' : ''}`}
                      />
                    </button>
                    <div
                      id={`faq-answer-${index}`}
                      role="region"
                      aria-labelledby={`faq-question-${index}`}
                      hidden={!isOpen}
                      className="border-t border-surface-100 px-5 py-4"
                      itemScope
                      itemProp="acceptedAnswer"
                      itemType="https://schema.org/Answer"
                    >
                      <p className="text-sm leading-relaxed text-surface-800/70" itemProp="text">
                        {item.answer}
                      </p>
                    </div>
                  </article>
                );
              })}
            </div>
            <p className="mt-8 text-center text-sm text-surface-800/50">
              {locale === 'tr' ? (
                <>
                  Daha fazla bilgi için{' '}
                  <a href={`${SITE_URL}/register`} className="font-medium text-brand-500 hover:underline">
                    ücretsiz hesap oluşturun
                  </a>
                  .
                </>
              ) : (
                <>
                  Learn more —{' '}
                  <a href={`${SITE_URL}/register`} className="font-medium text-brand-500 hover:underline">
                    create a free account
                  </a>
                  .
                </>
              )}
            </p>
          </div>
        </section>

        <section className="py-16">
          <Reveal className="mx-auto max-w-4xl px-4 sm:px-6">
            <div className="overflow-hidden rounded-3xl bg-brand-gradient-h px-8 py-12 text-center text-white shadow-2xl shadow-brand-500/25 sm:px-12">
              <Globe size={32} className="mx-auto mb-4 opacity-80" />
              <h2 className="text-3xl font-bold sm:text-4xl">{t.cta.title}</h2>
              <p className="mx-auto mt-4 max-w-2xl text-white/80">{t.cta.subtitle}</p>
              <button
                type="button"
                onClick={onRegister}
                className="mt-8 inline-flex items-center gap-2 rounded-xl bg-white px-6 py-3 text-base font-semibold text-brand-600 transition hover:bg-brand-50"
              >
                {t.cta.button}
                <ArrowRight size={18} />
              </button>
            </div>
          </Reveal>
        </section>
      </main>

      <footer className="border-t border-surface-200 bg-white">
        <div className="mx-auto grid max-w-6xl gap-10 px-4 py-14 sm:px-6 md:grid-cols-[1.4fr_1fr_1fr_1fr]">
          <div>
            <BrandLogo className="h-10" />
            <p className="mt-4 max-w-xs text-sm leading-relaxed text-surface-800/60">
              {locale === 'tr'
                ? 'Küçük işletmeler ve saha ekipleri için müşteri takip, satış hunisi ve gelir analizi — tek panelde.'
                : 'Customer tracking, sales funnel and revenue analytics for small businesses and field teams — in one panel.'}
            </p>
            <a
              href="https://behtechlabs.com"
              target="_blank"
              rel="noopener noreferrer"
              className="mt-5 inline-flex items-center gap-2 rounded-full border border-surface-200 px-4 py-2 text-sm font-semibold text-brand-500 transition hover:border-brand-500/40 hover:bg-brand-50"
            >
              <Globe size={15} />
              behtechlabs.com
              <ArrowRight size={14} />
            </a>
          </div>

          <div>
            <p className="eyebrow">{locale === 'tr' ? 'Ürün' : 'Product'}</p>
            <ul className="mt-4 space-y-2.5 text-sm text-surface-800/70">
              {([
                ['features', t.nav.features],
                ['workflow', t.nav.workflow],
                ['roles', t.nav.roles],
                ['faq', t.nav.faq],
              ] as const).map(([id, label]) => (
                <li key={id}>
                  <button type="button" onClick={() => scrollTo(id)} className="link-underline hover:text-brand-500">
                    {label}
                  </button>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <p className="eyebrow">{locale === 'tr' ? 'Hesap' : 'Account'}</p>
            <ul className="mt-4 space-y-2.5 text-sm text-surface-800/70">
              <li>
                <button type="button" onClick={onLogin} className="link-underline hover:text-brand-500">
                  {t.nav.login}
                </button>
              </li>
              <li>
                <button type="button" onClick={onRegister} className="link-underline hover:text-brand-500">
                  {t.nav.register}
                </button>
              </li>
            </ul>
          </div>

          <div>
            <p className="eyebrow">BehTech</p>
            <ul className="mt-4 space-y-2.5 text-sm text-surface-800/70">
              <li>
                <a href="https://behtechlabs.com" target="_blank" rel="noopener noreferrer" className="link-underline hover:text-brand-500">
                  {locale === 'tr' ? 'Web sitemiz' : 'Our website'}
                </a>
              </li>
              <li className="text-surface-800/50">{t.footer.tagline}</li>
            </ul>
          </div>
        </div>

        <div className="border-t border-surface-100">
          <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-2 px-4 py-5 text-xs text-surface-800/45 sm:flex-row sm:px-6">
            <p>© {new Date().getFullYear()} {t.footer.rights}</p>
            <a href="https://behtechlabs.com" target="_blank" rel="noopener noreferrer" className="hover:text-brand-500">
              behtechlabs.com
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
