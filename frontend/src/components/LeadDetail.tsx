import { useState } from 'react';
import {
  Building2,
  Calendar,
  Check,
  CircleDollarSign,
  Clock,
  Edit2,
  ExternalLink,
  FileText,
  Instagram,
  Phone,
  Plus,
  User,
  X,
} from '../ui-icons';
import type { Employee, Lead, LeadSignalItem, UserRole } from '../types';
import { formatCurrency, parseOfferAmount, toInstagramUrl } from '../utils';
import LeadCommunicationPanel from './LeadCommunicationPanel';
import AiLeadSummary from './ai/AiLeadSummary';
import LeadSignalsPanel from './ai/LeadSignalsPanel';
import ActivityHistory from './ActivityHistory';
import LeadAttachments from './LeadAttachments';
import LeadTasks from './tasks/LeadTasks';
import LeadOfferPanel from './LeadOfferPanel';
import ContactLogger from './team/ContactLogger';
import { useTeamCopy } from '../teamCopy';
import PriorityBadge from './PriorityBadge';
import StatusBadge from './StatusBadge';
import TagBadges from './TagBadges';

interface Props {
  lead: Lead;
  categoryLabel?: string;
  userRole: UserRole;
  senderDisplayName?: string;
  senderUsername?: string;
  onEdit: () => void;
  onClose: () => void;
  onAddPayment: (amount: number) => Promise<void>;
  /** Teklif, temas ya da araştırmacı bulgusu kaydı değiştirince müşteriyi yeniden yükler. */
  onLeadChanged: () => Promise<void> | void;
  /** Oturumdaki kişi; çalışan yalnızca kendi aktivitesini düzenler. */
  currentUserId?: number;
  /** Doluysa sahibi sorumlu seçebilir. */
  employees?: Employee[];
  onAssign?: (employeeId: number | null) => Promise<void>;
}

/** Araştırmacının bulduğu ve sahibin "doğru" dediği değer kayıttakiyle aynıysa küçük tik. */
function VerifiedTick({ show }: { show?: boolean }) {
  if (!show) return null;
  return (
    <span
      className="ml-1 inline-flex items-center gap-0.5 normal-case tracking-normal text-emerald-700"
      title="Araştırmacı buldu, siz doğruladınız"
      data-testid="field-verified"
    >
      <Check size={11} /> doğrulandı
    </span>
  );
}

function DetailItem({ label, value, verified }: { label: string; value?: string | null; verified?: boolean }) {
  const display = value?.trim();
  return (
    <div>
      <p className="text-[11px] font-medium uppercase tracking-wide text-surface-800/45">
        {label}
        <VerifiedTick show={verified && Boolean(display)} />
      </p>
      <p className="mt-0.5 text-sm text-surface-900">{display || '—'}</p>
    </div>
  );
}

function formatDateTime(value?: string) {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString('tr-TR', {
    day: '2-digit',
    month: 'long',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export default function LeadDetail({
  lead,
  categoryLabel,
  userRole,
  senderDisplayName,
  senderUsername,
  onEdit,
  onClose,
  onAddPayment,
  onLeadChanged,
  currentUserId,
  employees = [],
  onAssign,
}: Props) {
  const t = useTeamCopy();
  const isOwner = userRole === 'owner';
  const [historyKey, setHistoryKey] = useState(0);
  const [verifiedFields, setVerifiedFields] = useState<Set<string>>(new Set());
  const handleSignals = (signals: LeadSignalItem[]) =>
    setVerifiedFields(
      new Set(
        signals
          .filter((sg) => sg.feedback === 'correct' && sg.lead_status === 'same' && sg.lead_field)
          .map((sg) => sg.lead_field as string),
      ),
    );
  const [tab, setTab] = useState<'bilgiler' | 'gorevler' | 'aktiviteler' | 'dosyalar'>('bilgiler');
  const [paymentAmount, setPaymentAmount] = useState('');
  const [paymentSaving, setPaymentSaving] = useState(false);
  const [paymentError, setPaymentError] = useState('');
  const instagramUrl = lead.instagram ? toInstagramUrl(lead.instagram) : null;
  const offerAmount = lead.offer?.price ?? parseOfferAmount(lead.teklif);
  const received = Number(lead.satis_tutari || 0);
  const remaining = offerAmount != null ? Math.max(offerAmount - received, 0) : null;

  async function handleAddPayment() {
    const n = Number(String(paymentAmount).replace(',', '.'));
    if (!Number.isFinite(n) || n <= 0) {
      setPaymentError('Geçerli bir tutar girin');
      return;
    }
    setPaymentSaving(true);
    setPaymentError('');
    try {
      await onAddPayment(n);
      setPaymentAmount('');
    } catch (err) {
      setPaymentError(err instanceof Error ? err.message : 'Ödeme kaydedilemedi');
    } finally {
      setPaymentSaving(false);
    }
  }

  return (
    <div
      className="modal-overlay"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="modal-panel modal-panel-lg">
        <div className="shrink-0 border-b border-surface-200 px-5 py-4">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0 flex-1">
              <p className="text-xs text-surface-800/50">
                {categoryLabel || lead.category} · #{lead.id}
              </p>
              <h2 className="truncate text-lg font-semibold text-surface-900">{lead.isletme_adi}</h2>
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <StatusBadge durum={lead.durum} size="xs" />
                <PriorityBadge oncelik={lead.oncelik || 'orta'} size="xs" />
                <TagBadges tags={lead.tags || []} />
              </div>
            </div>
            <button onClick={onClose} className="rounded-lg p-1.5 hover:bg-surface-100">
              <X size={20} />
            </button>
          </div>

          <div className="mt-3 flex gap-1 border-b border-surface-100">
            <button
              type="button"
              onClick={() => setTab('bilgiler')}
              className={`border-b-2 px-3 py-2 text-sm font-medium ${
                tab === 'bilgiler' ? 'border-brand-500 text-brand-500' : 'border-transparent text-surface-800/60'
              }`}
            >
              Detaylar
            </button>
            <button
              type="button"
              onClick={() => setTab('gorevler')}
              className={`border-b-2 px-3 py-2 text-sm font-medium ${
                tab === 'gorevler' ? 'border-brand-500 text-brand-500' : 'border-transparent text-surface-800/60'
              }`}
            >
              Görevler
            </button>
            <button
              type="button"
              onClick={() => setTab('aktiviteler')}
              className={`border-b-2 px-3 py-2 text-sm font-medium ${
                tab === 'aktiviteler' ? 'border-brand-500 text-brand-500' : 'border-transparent text-surface-800/60'
              }`}
            >
              Aktivite Geçmişi
            </button>
            {isOwner && (
              <button
                type="button"
                onClick={() => setTab('dosyalar')}
                className={`border-b-2 px-3 py-2 text-sm font-medium ${
                  tab === 'dosyalar' ? 'border-brand-500 text-brand-500' : 'border-transparent text-surface-800/60'
                }`}
              >
                Dosyalar
              </button>
            )}
          </div>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4">
          {tab === 'bilgiler' ? (
            <div className="space-y-5">
              <ContactLogger
                lead={lead}
                onLogged={() => {
                  setHistoryKey((k) => k + 1);
                  void onLeadChanged();
                }}
              />

              <section>
                <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-surface-800">
                  <Building2 size={15} /> Temel Bilgiler
                </h3>
                <div className="grid gap-4 sm:grid-cols-2">
                  <DetailItem label="Yetkili" value={lead.yetkili} />
                  <DetailItem label="Şehir" value={lead.sehir} />
                  {onAssign && employees.length > 0 ? (
                    <label className="block">
                      <span className="text-[11px] font-medium uppercase tracking-wide text-surface-800/45">{t.assignee}</span>
                      <select
                        className="input-field mt-1 py-1.5 text-sm"
                        value={lead.assigned_user_id ?? ''}
                        onChange={(e) => void onAssign(e.target.value ? Number(e.target.value) : null)}
                        data-testid="lead-assignee"
                      >
                        <option value="">{t.owner}</option>
                        {employees.map((person) => (
                          <option key={person.id} value={person.id}>{person.display_name?.trim() || person.username}</option>
                        ))}
                      </select>
                    </label>
                  ) : null}
                </div>
              </section>

              <AiLeadSummary leadId={lead.id} />

              {isOwner && (
                <LeadSignalsPanel
                  leadId={lead.id}
                  onSignals={handleSignals}
                  onLeadChanged={() => void onLeadChanged()}
                />
              )}

              <LeadCommunicationPanel
                leadId={lead.id}
                lead={lead}
                category={lead.category}
                role={userRole}
                senderDisplayName={senderDisplayName}
                senderUsername={senderUsername}
              />

              <section>
                <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-surface-800">
                  <Phone size={15} /> İletişim Bilgileri
                </h3>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <p className="text-[11px] font-medium uppercase tracking-wide text-surface-800/45">
                      Instagram
                      <VerifiedTick show={verifiedFields.has('instagram') && Boolean(lead.instagram)} />
                    </p>
                    {lead.instagram ? (
                      instagramUrl ? (
                        <a
                          href={instagramUrl}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="mt-0.5 inline-flex items-center gap-1 text-sm text-brand-500 hover:underline"
                        >
                          <Instagram size={14} />
                          {lead.instagram}
                          <ExternalLink size={12} />
                        </a>
                      ) : (
                        <p className="mt-0.5 text-sm">{lead.instagram}</p>
                      )
                    ) : (
                      <p className="mt-0.5 text-sm text-surface-900">—</p>
                    )}
                  </div>
                  <DetailItem label="WhatsApp / Telefon" value={lead.whatsapp} verified={verifiedFields.has('whatsapp')} />
                  <DetailItem label="E-posta" value={lead.eposta} verified={verifiedFields.has('eposta')} />
                  <DetailItem label="İlk İletişim Kanalı" value={lead.ilk_iletisim_kanali} />
                  <DetailItem
                    label="İlk Mesaj"
                    value={
                      lead.ilk_mesaj_tarihi
                        ? `${lead.ilk_mesaj_tarihi}${lead.ilk_mesaj_saati ? ` ${lead.ilk_mesaj_saati}` : ''}`
                        : undefined
                    }
                  />
                </div>
              </section>

              <section>
                <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-surface-800">
                  <Calendar size={15} /> Takip & Süreç
                </h3>
                <div className="grid gap-4 sm:grid-cols-2">
                  <DetailItem label="Takip 1" value={lead.takip_1} />
                  <DetailItem label="Takip 2" value={lead.takip_2} />
                  <DetailItem
                    label="Demo"
                    value={lead.demo_gonderildi ? lead.demo_tarihi || 'Gönderildi' : undefined}
                  />
                  <DetailItem
                    label="Görüşme"
                    value={
                      lead.gorusme_tarihi
                        ? `${lead.gorusme_tarihi}${lead.gorusme_saati ? ` ${lead.gorusme_saati}` : ''}`
                        : undefined
                    }
                  />
                  <DetailItem label="Sonuç" value={lead.sonuc} />
                  <LeadOfferPanel lead={lead} onChanged={onLeadChanged} />
                    <div className="sm:col-span-2 rounded-xl border border-emerald-100 bg-emerald-50/40 p-3">
                      <p className="text-[11px] font-medium uppercase tracking-wide text-surface-800/45">
                        Alınan miktar
                      </p>
                      <p className="mt-1 flex items-center gap-1 text-sm font-semibold text-emerald-700">
                        <CircleDollarSign size={14} />
                        {received > 0 ? formatCurrency(received) : 'Henüz ödeme yok'}
                      </p>
                      {remaining != null && offerAmount != null && received > 0 && (
                        <p className="mt-1 text-xs text-surface-800/60">
                          Teklif {formatCurrency(offerAmount)}
                          {remaining > 0
                            ? ` · kalan ${formatCurrency(remaining)}`
                            : ' · teklif tamamen alındı'}
                        </p>
                      )}
                      {lead.satis_tarihi ? (
                        <p className="mt-0.5 text-xs text-surface-800/50">İlk ödeme: {lead.satis_tarihi}</p>
                      ) : null}
                        <div className="mt-3 flex flex-wrap items-center gap-2">
                          <input
                            type="number"
                            min="0"
                            step="1"
                            className="input-field max-w-[160px]"
                            value={paymentAmount}
                            onChange={(e) => setPaymentAmount(e.target.value)}
                            placeholder="Örn. 4500"
                            onKeyDown={(e) => {
                              if (e.key === 'Enter') {
                                e.preventDefault();
                                void handleAddPayment();
                              }
                            }}
                          />
                          <button
                            type="button"
                            className="btn-primary"
                            disabled={paymentSaving}
                            onClick={() => void handleAddPayment()}
                          >
                            <Plus size={16} />
                            {paymentSaving ? 'Ekleniyor…' : 'Ekle'}
                          </button>
                        </div>
                      {paymentError ? (
                        <p className="mt-2 text-xs text-red-600">{paymentError}</p>
                      ) : (
                        <p className="mt-2 text-[11px] text-surface-800/50">
                          Kapora veya kısmi ödeme ekleyin.
                        </p>
                      )}
                    </div>
                </div>
              </section>

              {lead.notlar && (
                <section>
                  <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold text-surface-800">
                    <FileText size={15} /> Notlar
                  </h3>
                  <p className="whitespace-pre-wrap rounded-lg border border-surface-200 bg-surface-50 px-3 py-2 text-sm text-surface-800/80">
                    {lead.notlar}
                  </p>
                </section>
              )}

              <section className="grid gap-3 border-t border-surface-100 pt-4 text-xs text-surface-800/50 sm:grid-cols-2">
                <p className="flex items-center gap-1">
                  <Clock size={12} />
                  Oluşturulma: {formatDateTime(lead.created_at)}
                </p>
                <p className="flex items-center gap-1">
                  <User size={12} />
                  Son güncelleme: {formatDateTime(lead.updated_at)}
                </p>
              </section>
            </div>
          ) : tab === 'gorevler' ? (
            <LeadTasks leadId={lead.id} />
          ) : tab === 'aktiviteler' ? (
            <ActivityHistory key={historyKey} leadId={lead.id} onlyActorId={isOwner ? undefined : currentUserId} />
          ) : (
            <LeadAttachments leadId={lead.id} />
          )}
        </div>

        <div className="flex shrink-0 justify-end gap-2 border-t border-surface-200 px-5 py-3">
          <button type="button" onClick={onClose} className="btn-secondary">
            Kapat
          </button>
            <button type="button" onClick={onEdit} className="btn-primary">
              <Edit2 size={16} />
              Düzenle
            </button>
        </div>
      </div>
    </div>
  );
}
