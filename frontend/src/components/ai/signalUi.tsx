import type { SignalConfidence } from '../../types';

export const SIGNAL_TYPE_LABEL: Record<string, string> = {
  website: 'Web sitesi',
  instagram: 'Instagram',
  facebook: 'Facebook',
  booking_system: 'Randevu sistemi',
  booking_link: 'Randevu bağlantısı',
  booking_method: 'Randevu yöntemi',
  whatsapp: 'WhatsApp',
  phone: 'Telefon',
  email: 'E-posta',
};

export function signalTypeLabel(type: string): string {
  return SIGNAL_TYPE_LABEL[type] ?? type;
}

const CONFIDENCE_STYLE: Record<SignalConfidence, { label: string; className: string; hint: string }> = {
  verified: {
    label: 'Doğrulanmış',
    className: 'bg-emerald-100 text-emerald-800',
    hint: 'Kaynakta alıntı kodla doğrulandı',
  },
  inferred: {
    label: 'Çıkarım',
    className: 'bg-amber-100 text-amber-800',
    hint: 'Kanıttan türetildi, kaynağı doğrulanmadı',
  },
  not_found: {
    label: 'Tespit edilmedi',
    className: 'bg-surface-200 text-surface-800/70',
    hint: 'Arandı ama bulunamadı (yokluk kanıtı değildir)',
  },
};

export function ConfidenceChip({ confidence }: { confidence: SignalConfidence }) {
  const s = CONFIDENCE_STYLE[confidence] ?? CONFIDENCE_STYLE.inferred;
  return (
    <span className={`inline-block shrink-0 rounded-full px-2 py-0.5 text-[11px] font-semibold ${s.className}`} title={s.hint}>
      {s.label}
    </span>
  );
}

export function isHttpUrl(value: string | null | undefined): value is string {
  return !!value && /^https?:\/\//i.test(value);
}
