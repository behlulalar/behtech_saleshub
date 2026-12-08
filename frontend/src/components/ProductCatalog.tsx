import { useEffect, useState } from 'react';
import { api } from '../api';
import { Archive, Edit2, Plus, RefreshCw, Save, X } from '../ui-icons';
import type { Category, Product, ProductCurrency, ProductInput, ProductMonths } from '../types';
import { PRODUCT_MONTHS } from '../types';
import { formatMoney, parseTrAmount } from '../utils';

interface Props {
  categories: Category[];
  onClose: () => void;
}

type PriceDraft = Record<ProductMonths, string>;

const EMPTY_PRICES: PriceDraft = { 1: '', 3: '', 6: '', 12: '' };

interface Draft {
  name: string;
  description: string;
  category: string;
  currency: ProductCurrency;
  prices: PriceDraft;
}

const EMPTY: Draft = { name: '', description: '', category: '', currency: 'TRY', prices: EMPTY_PRICES };

function toDraft(p: Product): Draft {
  const prices = { ...EMPTY_PRICES };
  for (const row of p.prices) prices[row.months] = String(row.price);
  return { name: p.name, description: p.description, category: p.category, currency: p.currency, prices };
}


/** Ayarlar → Ürünler ve fiyatlar. Ürünler silinmez, arşivlenir; fiyat her sürenin toplam tutarıdır. */
export default function ProductCatalog({ categories, onClose }: Props) {
  const [products, setProducts] = useState<Product[]>([]);
  const [showArchived, setShowArchived] = useState(false);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState<Product | null>(null);
  const [draft, setDraft] = useState<Draft>(EMPTY);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const load = async (archived = showArchived) => {
    setLoading(true);
    try {
      setProducts(await api.getProducts(archived));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Ürünler yüklenemedi');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load(showArchived);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [showArchived]);

  const startEdit = (p: Product | null) => {
    setEditing(p);
    setDraft(p ? toDraft(p) : EMPTY);
    setError('');
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!draft.name.trim()) {
      setError('Ürün adı zorunludur.');
      return;
    }
    const prices: ProductInput['prices'] = [];
    for (const { months, label } of PRODUCT_MONTHS) {
      const value = parseTrAmount(draft.prices[months]);
      if (value === null) continue;
      if (!Number.isFinite(value) || value < 0) {
        setError(`${label} fiyatı geçerli bir sayı olmalı.`);
        return;
      }
      prices.push({ months, price: Math.round(value * 100) / 100 });
    }
    const body: ProductInput = {
      name: draft.name.trim(),
      description: draft.description.trim(),
      category: draft.category,
      currency: draft.currency,
      prices,
    };
    setSaving(true);
    setError('');
    try {
      if (editing) await api.updateProduct(editing.id, body);
      else await api.createProduct(body);
      startEdit(null);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Kayıt başarısız');
    } finally {
      setSaving(false);
    }
  };

  const toggleArchive = async (p: Product) => {
    setError('');
    try {
      if (p.archived) await api.unarchiveProduct(p.id);
      else await api.archiveProduct(p.id);
      if (editing?.id === p.id) startEdit(null);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'İşlem başarısız');
    }
  };

  const categoryLabel = (id: string) => categories.find((c) => c.id === id)?.label ?? id;

  return (
    <div className="modal-overlay-scroll">
      <div className="modal-panel-static modal-panel-lg max-h-[92dvh] overflow-y-auto lg:max-h-none">
        <div className="flex items-center justify-between border-b border-surface-200 px-6 py-4">
          <div>
            <h2 className="text-lg font-semibold">Ürünler ve fiyatlar</h2>
            <p className="text-xs text-surface-800/50">
              Liste fiyatları; teklif verirken buradan seçilir. Fiyat, sürenin toplam tutarıdır.
            </p>
          </div>
          <button onClick={onClose} className="rounded-lg p-1.5 hover:bg-surface-100" aria-label="Kapat">
            <X size={20} />
          </button>
        </div>

        <div className="grid gap-6 p-6 md:grid-cols-2">
          <div>
            <div className="mb-3 flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-surface-800">Ürünler</h3>
              <label className="flex items-center gap-1.5 text-xs text-surface-800/60">
                <input type="checkbox" checked={showArchived} onChange={(e) => setShowArchived(e.target.checked)} />
                Arşivdekileri göster
              </label>
            </div>
            <div className="max-h-96 space-y-2 overflow-y-auto" data-testid="product-list">
              {loading ? (
                <p className="text-sm text-surface-800/50">Yükleniyor…</p>
              ) : products.length === 0 ? (
                <p className="text-sm text-surface-800/50">Henüz ürün yok. Sağdan ilk ürününüzü ekleyin.</p>
              ) : (
                products.map((p) => (
                  <div
                    key={p.id}
                    className={`rounded-lg border px-3 py-2.5 ${
                      editing?.id === p.id ? 'border-brand-500 bg-brand-50' : 'border-surface-200'
                    } ${p.archived ? 'opacity-60' : ''}`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium text-surface-900">
                          {p.name}
                          {p.archived ? <span className="ml-1.5 text-xs font-normal text-surface-800/50">(arşivde)</span> : null}
                        </p>
                        <p className="text-xs text-surface-800/50">
                          {p.category ? categoryLabel(p.category) : 'Tüm sektörler'}
                        </p>
                      </div>
                      <div className="flex shrink-0 gap-1">
                        {!p.archived ? (
                          <button
                            onClick={() => startEdit(p)}
                            className="rounded-lg p-1.5 text-surface-800/60 hover:bg-surface-100 hover:text-brand-500"
                            aria-label="Düzenle"
                            title="Düzenle"
                          >
                            <Edit2 size={14} />
                          </button>
                        ) : null}
                        <button
                          onClick={() => void toggleArchive(p)}
                          className="rounded-lg p-1.5 text-surface-800/60 hover:bg-surface-100"
                          aria-label={p.archived ? 'Arşivden çıkar' : 'Arşivle'}
                          title={p.archived ? 'Arşivden çıkar' : 'Arşivle'}
                        >
                          {p.archived ? <RefreshCw size={14} /> : <Archive size={14} />}
                        </button>
                      </div>
                    </div>
                    {p.prices.length ? (
                      <ul className="mt-1.5 flex flex-wrap gap-1.5">
                        {p.prices.map((row) => (
                          <li
                            key={row.months}
                            className="rounded bg-surface-100 px-2 py-0.5 text-xs text-surface-800"
                            title={row.months > 1 ? `Aylık karşılığı ${formatMoney(row.monthly, p.currency)}` : undefined}
                          >
                            {row.label}: {formatMoney(row.price, p.currency)}
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="mt-1 text-xs text-amber-700">Fiyat girilmemiş</p>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <h3 className="text-sm font-semibold text-surface-800">{editing ? 'Ürünü düzenle' : 'Yeni ürün'}</h3>

            {error && <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-600">{error}</p>}

            <div>
              <label className="label-field" htmlFor="product-name">Ürün adı *</label>
              <input
                id="product-name"
                className="input-field"
                value={draft.name}
                onChange={(e) => setDraft({ ...draft, name: e.target.value })}
                placeholder="Örn: Randevu Sistemi"
                maxLength={120}
                required
              />
            </div>

            <div>
              <label className="label-field" htmlFor="product-desc">Açıklama</label>
              <textarea
                id="product-desc"
                className="input-field min-h-[64px]"
                value={draft.description}
                onChange={(e) => setDraft({ ...draft, description: e.target.value })}
                placeholder="Neleri kapsıyor? (isteğe bağlı)"
                maxLength={2000}
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="label-field" htmlFor="product-category">Sektör</label>
                <select
                  id="product-category"
                  className="input-field"
                  value={draft.category}
                  onChange={(e) => setDraft({ ...draft, category: e.target.value })}
                >
                  <option value="">Tüm sektörler</option>
                  {categories.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.label}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="label-field" htmlFor="product-currency">Para birimi</label>
                <select
                  id="product-currency"
                  className="input-field"
                  value={draft.currency}
                  onChange={(e) => setDraft({ ...draft, currency: e.target.value as ProductCurrency })}
                >
                  <option value="TRY">TRY (₺)</option>
                  <option value="USD">USD ($)</option>
                  <option value="EUR">EUR (€)</option>
                </select>
              </div>
            </div>

            <fieldset>
              <legend className="label-field">Liste fiyatları (sürenin toplamı)</legend>
              <div className="grid grid-cols-2 gap-3">
                {PRODUCT_MONTHS.map(({ months, label }) => (
                  <div key={months}>
                    <label className="mb-1 block text-xs text-surface-800/60" htmlFor={`price-${months}`}>
                      {label}
                    </label>
                    <input
                      id={`price-${months}`}
                      className="input-field"
                      inputMode="decimal"
                      value={draft.prices[months]}
                      onChange={(e) => setDraft({ ...draft, prices: { ...draft.prices, [months]: e.target.value } })}
                      placeholder="Boş bırakılabilir"
                    />
                  </div>
                ))}
              </div>
            </fieldset>

            <div className="flex gap-2 pt-2">
              {editing && (
                <button type="button" onClick={() => startEdit(null)} className="btn-secondary flex-1 justify-center">
                  Vazgeç
                </button>
              )}
              <button type="submit" disabled={saving} className="btn-primary flex flex-1 items-center justify-center gap-2">
                {editing ? <Save size={16} /> : <Plus size={16} />}
                {saving ? 'Kaydediliyor…' : editing ? 'Kaydet' : 'Ürün ekle'}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
