import { useEffect, useMemo, useState } from 'react';
import { api } from '../api';
import { Plus, X } from '../ui-icons';
import type { Lead, Product, ProductMonths } from '../types';
import { PRODUCT_MONTHS } from '../types';
import { formatMoney, parseTrAmount } from '../utils';

interface Props {
  lead: Lead;
  /** Teklif kaydedilince/kaldırılınca lead'i yeniden yükler. */
  onChanged: () => Promise<void> | void;
}

function todayIso(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

const monthsLabel = (m: number | null) => PRODUCT_MONTHS.find((x) => x.months === m)?.label ?? (m ? `${m} ay` : '');

/** Lead detayında teklif: katalogdan ürün + süre seçilir, fiyat katalogdan gelir (indirim için değiştirilebilir). */
export default function LeadOfferPanel({ lead, onChanged }: Props) {
  const offer = lead.offer ?? null;
  const [open, setOpen] = useState(false);
  const [products, setProducts] = useState<Product[] | null>(null);
  const [productId, setProductId] = useState<number | ''>('');
  const [months, setMonths] = useState<ProductMonths>(1);
  const [price, setPrice] = useState('');
  const [date, setDate] = useState(todayIso());
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!open || products) return;
    api
      .getProducts()
      .then((rows) => {
        const sorted = [...rows].sort(
          (a, b) => Number(b.category === lead.category) - Number(a.category === lead.category),
        );
        setProducts(sorted);
        if (sorted.length) setProductId(sorted[0].id);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Ürünler yüklenemedi'));
  }, [open, products, lead.category]);

  const product = useMemo(() => products?.find((p) => p.id === productId) ?? null, [products, productId]);

  // Ürün ya da süre değişince fiyatı katalogdan doldur.
  useEffect(() => {
    if (!product) return;
    const row = product.prices.find((p) => p.months === months);
    setPrice(row ? String(row.price) : '');
  }, [product, months]);

  const save = async () => {
    if (!product) {
      setError('Önce bir ürün seçin.');
      return;
    }
    const value = parseTrAmount(price);
    if (value === null || !Number.isFinite(value) || value < 0) {
      setError('Geçerli bir fiyat girin.');
      return;
    }
    setSaving(true);
    setError('');
    try {
      await api.setLeadOffer(lead.id, { product_id: product.id, months, price: Math.round(value * 100) / 100, date });
      setOpen(false);
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Teklif kaydedilemedi');
    } finally {
      setSaving(false);
    }
  };

  const clear = async () => {
    setError('');
    try {
      await api.clearLeadOffer(lead.id);
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Teklif kaldırılamadı');
    }
  };

  const catalogPrice = product?.prices.find((p) => p.months === months)?.price;
  const typed = parseTrAmount(price);
  const discounted = catalogPrice != null && typed != null && Number.isFinite(typed) && typed < catalogPrice;

  return (
    <div className="sm:col-span-2 rounded-xl border border-surface-200 p-3" data-testid="lead-offer">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="text-[11px] font-medium uppercase tracking-wide text-surface-800/45">Teklif</p>
          {offer && offer.price != null ? (
            <>
              <p className="mt-0.5 text-sm font-medium text-surface-900">
                {offer.product_name || 'Ürün'} · {monthsLabel(offer.months)} · {formatMoney(offer.price, offer.currency)}
              </p>
              {offer.date ? <p className="text-xs text-surface-800/50">Teklif tarihi: {offer.date}</p> : null}
            </>
          ) : (
            <p className="mt-0.5 text-sm text-surface-900">{lead.teklif?.trim() || '—'}</p>
          )}
        </div>
        <div className="flex shrink-0 gap-1">
          {offer ? (
            <button
              type="button"
              onClick={() => void clear()}
              className="rounded-lg p-1.5 text-surface-800/50 hover:bg-surface-100 hover:text-rose-600"
              title="Katalog teklifini kaldır"
              aria-label="Katalog teklifini kaldır"
            >
              <X size={14} />
            </button>
          ) : null}
          {!open ? (
            <button type="button" onClick={() => setOpen(true)} className="btn-secondary text-xs">
              <Plus size={14} />
              {offer ? 'Teklifi değiştir' : 'Katalogdan teklif ver'}
            </button>
          ) : null}
        </div>
      </div>

      {open ? (
        <div className="mt-3 space-y-3 border-t border-surface-100 pt-3">
          {error ? <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-600">{error}</p> : null}
          {products && products.length === 0 ? (
            <p className="text-sm text-surface-800/60">
              Katalogda ürün yok. Önce Ayarlar → Ürünler ve fiyatlar'dan ürün ekleyin.
            </p>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label className="label-field" htmlFor="offer-product">Ürün</label>
                <select
                  id="offer-product"
                  className="input-field"
                  value={productId}
                  onChange={(e) => setProductId(Number(e.target.value))}
                  disabled={!products}
                >
                  {(products ?? []).map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="label-field" htmlFor="offer-months">Süre</label>
                <select
                  id="offer-months"
                  className="input-field"
                  value={months}
                  onChange={(e) => setMonths(Number(e.target.value) as ProductMonths)}
                >
                  {PRODUCT_MONTHS.map(({ months: m, label }) => {
                    const row = product?.prices.find((p) => p.months === m);
                    return (
                      <option key={m} value={m}>
                        {label}
                        {row ? ` — ${formatMoney(row.price, product?.currency)}` : ' — katalogda yok'}
                      </option>
                    );
                  })}
                </select>
              </div>
              <div>
                <label className="label-field" htmlFor="offer-price">Fiyat ({product?.currency ?? 'TRY'})</label>
                <input
                  id="offer-price"
                  className="input-field"
                  inputMode="decimal"
                  value={price}
                  onChange={(e) => setPrice(e.target.value)}
                  placeholder="Katalogda yoksa elle girin"
                />
                {discounted ? (
                  <p className="mt-1 text-xs text-amber-700">Liste fiyatı {formatMoney(catalogPrice!, product?.currency)}</p>
                ) : null}
              </div>
              <div>
                <label className="label-field" htmlFor="offer-date">Teklif tarihi</label>
                <input
                  id="offer-date"
                  type="date"
                  className="input-field"
                  value={date}
                  onChange={(e) => setDate(e.target.value)}
                />
              </div>
            </div>
          )}
          <div className="flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setOpen(false)} disabled={saving}>
              Vazgeç
            </button>
            {products && products.length > 0 ? (
              <button type="button" className="btn-primary" onClick={() => void save()} disabled={saving}>
                {saving ? 'Kaydediliyor…' : 'Teklifi kaydet'}
              </button>
            ) : null}
          </div>
        </div>
      ) : error ? (
        <p className="mt-2 text-sm text-red-600">{error}</p>
      ) : null}
    </div>
  );
}
