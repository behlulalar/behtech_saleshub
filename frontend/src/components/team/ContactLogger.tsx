/**
 * Arama / ziyaret kaydı: düğmeye basınca telefon ya da harita açılır, sonuç aynı yerde birkaç dokunuşla yazılır.
 * Sonuç durumu günceller, seçilen gün için takip görevi açar.
 */
import { useState } from 'react';
import { MapPin, MessageCircle, Phone, Store } from '../../ui-icons';
import { api } from '../../api';
import { useLocale } from '../../i18n/locale';
import { OLUMSUZ_SEBEPLER, lostReasonLabel } from '../../lostReasons';
import { useTeamCopy } from '../../teamCopy';
import type { ContactLogData } from '../../types';
import { toTelUrl } from '../../utils';
import { notifyTasksChanged } from '../tasks/taskEvents';
import { addDays, localISO } from '../tasks/taskDates';

type Channel = ContactLogData['channel'];

const inDays = (days: number) => addDays(localISO(), days);

export default function ContactLogger({
  lead,
  onLogged,
  onMessage,
}: {
  lead: { id: number; whatsapp: string; maps_url: string };
  onLogged: () => void;
  /** Verilirse "Mesaj" düğmesi görünür (hazır mesajlar müşteri kartındadır). */
  onMessage?: () => void;
}) {
  const t = useTeamCopy();
  const { locale } = useLocale();
  const [channel, setChannel] = useState<Channel | null>(null);
  const [outcome, setOutcome] = useState<ContactLogData['outcome'] | null>(null);
  const [note, setNote] = useState('');
  const [next, setNext] = useState('');
  const [picking, setPicking] = useState(false);
  const [lost, setLost] = useState(false);
  const [reason, setReason] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const telUrl = lead.whatsapp ? toTelUrl(lead.whatsapp) : null;

  const open = (value: Channel) => {
    setChannel(value);
    setOutcome(null);
    setNote('');
    setNext('');
    setPicking(false);
    setLost(false);
    setReason('');
    setError('');
  };

  const chooseOutcome = (value: ContactLogData['outcome']) => {
    setOutcome(value);
    setLost(false);
    setPicking(false);
    setNext(value === 'missed' ? inDays(1) : '');
  };

  const save = async () => {
    if (!channel || !outcome) return;
    setSaving(true);
    setError('');
    try {
      await api.logContact(lead.id, {
        channel,
        outcome,
        note: note.trim(),
        next_date: !lost && next ? next : null,
        ...(lost ? { durum: 'Olumsuz', olumsuz_sebep: reason } : {}),
      });
      setChannel(null);
      notifyTasksChanged();
      onLogged();
    } catch (err) {
      setError(err instanceof Error ? err.message : t.saveFailed);
    } finally {
      setSaving(false);
    }
  };

  const chip = (active: boolean) =>
    `min-h-9 rounded-lg border px-3 py-1.5 text-sm transition ${
      active ? 'ink-chip border-transparent' : 'border-surface-200 text-surface-800/75 hover:border-surface-400'
    }`;
  const action = 'btn-secondary min-h-9 px-3 py-1.5 text-sm';
  const presets: [string, string][] = [
    ['', t.nextNone],
    [inDays(1), t.nextTomorrow],
    [inDays(3), t.next3],
    [inDays(7), t.next7],
  ];

  return (
    <div data-testid="contact-logger" onClick={(e) => e.stopPropagation()}>
      <div className="flex flex-wrap gap-2">
        {telUrl ? (
          <a href={telUrl} onClick={() => open('call')} className={action}>
            <Phone size={15} />
            {t.call}
          </a>
        ) : null}
        {onMessage && lead.whatsapp ? (
          <button type="button" onClick={onMessage} className={action}>
            <MessageCircle size={15} />
            {t.message}
          </button>
        ) : null}
        <button type="button" onClick={() => open('visit')} className={action}>
          <Store size={15} />
          {t.visit}
        </button>
        {lead.maps_url ? (
          <a href={lead.maps_url} target="_blank" rel="noopener noreferrer" className={action}>
            <MapPin size={15} />
            <span className="max-sm:sr-only">{t.directions}</span>
          </a>
        ) : null}
      </div>

      {channel ? (
        <div className="mt-3 space-y-3 rounded-lg border border-surface-200 bg-surface-50 p-3">
          <div>
            <p className="mb-1.5 text-sm font-medium text-surface-900">{channel === 'call' ? t.callResult : t.visitResult}</p>
            <div className="flex flex-wrap gap-2">
              <button type="button" aria-pressed={outcome === 'reached'} onClick={() => chooseOutcome('reached')} className={chip(outcome === 'reached')}>
                {channel === 'call' ? t.callReached : t.visitReached}
              </button>
              <button type="button" aria-pressed={outcome === 'missed'} onClick={() => chooseOutcome('missed')} className={chip(outcome === 'missed')}>
                {channel === 'call' ? t.callMissed : t.visitMissed}
              </button>
              {outcome === 'reached' ? (
                <button type="button" aria-pressed={lost} onClick={() => setLost((v) => !v)} className={chip(lost)}>
                  {t.notInterested}
                </button>
              ) : null}
            </div>
          </div>

          {outcome && lost ? (
            <select className="input-field" value={reason} onChange={(e) => setReason(e.target.value)} aria-label={t.reason}>
              <option value="">{t.reason}</option>
              {OLUMSUZ_SEBEPLER.map((r) => (
                <option key={r.key} value={r.key}>
                  {lostReasonLabel(r.key, locale)}
                </option>
              ))}
            </select>
          ) : null}

          {outcome && !lost ? (
            <div>
              <p className="mb-1.5 text-sm font-medium text-surface-900">{t.next}</p>
              <div className="flex flex-wrap gap-2">
                {presets.map(([value, label]) => (
                  <button
                    key={label}
                    type="button"
                    aria-pressed={!picking && next === value}
                    onClick={() => {
                      setPicking(false);
                      setNext(value);
                    }}
                    className={chip(!picking && next === value)}
                  >
                    {label}
                  </button>
                ))}
                <button type="button" aria-pressed={picking} onClick={() => setPicking(true)} className={chip(picking)}>
                  {t.nextPick}
                </button>
                {picking ? (
                  <input type="date" className="input-field w-auto py-1.5" min={localISO()} value={next} onChange={(e) => setNext(e.target.value)} aria-label={t.nextPick} />
                ) : null}
              </div>
            </div>
          ) : null}

          {outcome ? (
            <input className="input-field" value={note} maxLength={1000} onChange={(e) => setNote(e.target.value)} placeholder={t.note} aria-label={t.note} />
          ) : null}
          {error ? <p className="text-sm text-red-700">{error}</p> : null}
          <div className="flex gap-2">
            <button type="button" onClick={() => void save()} disabled={!outcome || saving} className="btn-primary px-3 py-1.5 text-sm">
              {saving ? t.saving : t.save}
            </button>
            <button type="button" onClick={() => setChannel(null)} disabled={saving} className="btn-secondary px-3 py-1.5 text-sm">
              {t.cancel}
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
