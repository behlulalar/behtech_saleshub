/**
 * Asistan cevabının altındaki Doğru/Yanlış geri bildirimi. "Yanlış" seçilince düzeltme kutusu açılır;
 * kaydedilen düzeltmeler sonraki benzer sorularda modele örnek olarak verilir.
 */

import { useState } from 'react';
import { Check, Loader2, X } from 'lucide-react';
import { api } from '../../api';

export type FeedbackState = { feedback: 'correct' | 'wrong' | null; correction: string };

type Labels = {
  feedbackCorrect: string;
  feedbackWrong: string;
  feedbackThanks: string;
  feedbackWrongSaved: string;
  feedbackPlaceholder: string;
  feedbackSave: string;
  feedbackCancel: string;
  feedbackEdit: string;
  feedbackUndo: string;
  feedbackFailed: string;
};

export default function AnswerFeedback({
  conversationId,
  messageId,
  value,
  labels,
  onChange,
}: {
  conversationId: number;
  messageId: number;
  value: FeedbackState;
  labels: Labels;
  onChange: (next: FeedbackState) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(value.correction);
  const [err, setErr] = useState('');

  const save = async (verdict: 'correct' | 'wrong', correction = '') => {
    setBusy(true);
    setErr('');
    try {
      const res = await api.setAssistantFeedback(conversationId, messageId, { verdict, correction });
      onChange({ feedback: res.feedback, correction: res.feedback_correction ?? '' });
      setEditing(false);
    } catch {
      setErr(labels.feedbackFailed);
    } finally {
      setBusy(false);
    }
  };

  const undo = async () => {
    setBusy(true);
    setErr('');
    try {
      await api.clearAssistantFeedback(conversationId, messageId);
      onChange({ feedback: null, correction: '' });
      setDraft('');
      setEditing(false);
    } catch {
      setErr(labels.feedbackFailed);
    } finally {
      setBusy(false);
    }
  };

  const pill = 'inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium transition disabled:opacity-50';
  const link = 'text-xs text-surface-800/50 hover:text-surface-800 hover:underline disabled:opacity-50';

  if (editing) {
    return (
      <div className="mt-2 space-y-2" data-testid="answer-feedback-form">
        <textarea
          value={draft}
          onChange={(e) => setDraft(e.target.value.slice(0, 1000))}
          placeholder={labels.feedbackPlaceholder}
          rows={3}
          autoFocus
          className="w-full resize-y rounded-xl border border-surface-200 bg-white px-3 py-2 text-sm text-surface-900 placeholder:text-surface-800/40 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
        />
        <div className="flex flex-wrap items-center gap-2">
          <button type="button" disabled={busy} onClick={() => void save('wrong', draft)} className="btn-primary text-xs">
            {busy ? <Loader2 size={12} className="animate-spin" /> : null}
            {labels.feedbackSave}
          </button>
          <button type="button" disabled={busy} onClick={() => setEditing(false)} className={link}>
            {labels.feedbackCancel}
          </button>
          {err ? <span className="text-xs text-red-700">{err}</span> : null}
        </div>
      </div>
    );
  }

  if (value.feedback === 'correct') {
    return (
      <div className="mt-2 flex flex-wrap items-center gap-2" data-testid="answer-feedback">
        <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700">
          <Check size={12} /> {labels.feedbackThanks}
        </span>
        <button type="button" disabled={busy} onClick={() => void undo()} className={link}>
          {labels.feedbackUndo}
        </button>
        {err ? <span className="text-xs text-red-700">{err}</span> : null}
      </div>
    );
  }

  if (value.feedback === 'wrong') {
    return (
      <div className="mt-2 space-y-1 rounded-xl border border-red-100 bg-red-50/60 px-3 py-2" data-testid="answer-feedback">
        <p className="inline-flex items-center gap-1 text-xs font-medium text-red-700">
          <X size={12} /> {labels.feedbackWrongSaved}
        </p>
        {value.correction ? <p className="whitespace-pre-wrap text-sm text-surface-900">{value.correction}</p> : null}
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            disabled={busy}
            onClick={() => {
              setDraft(value.correction);
              setEditing(true);
            }}
            className={link}
          >
            {labels.feedbackEdit}
          </button>
          <button type="button" disabled={busy} onClick={() => void undo()} className={link}>
            {labels.feedbackUndo}
          </button>
          {err ? <span className="text-xs text-red-700">{err}</span> : null}
        </div>
      </div>
    );
  }

  return (
    <div className="mt-2 flex flex-wrap items-center gap-1.5" data-testid="answer-feedback">
      <button
        type="button"
        disabled={busy}
        onClick={() => void save('correct')}
        className={`${pill} border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100`}
        data-testid="answer-correct"
      >
        <Check size={12} /> {labels.feedbackCorrect}
      </button>
      <button
        type="button"
        disabled={busy}
        onClick={() => {
          setDraft('');
          setEditing(true);
        }}
        className={`${pill} border-red-200 bg-red-50 text-red-700 hover:bg-red-100`}
        data-testid="answer-wrong"
      >
        <X size={12} /> {labels.feedbackWrong}
      </button>
      {err ? <span className="text-xs text-red-700">{err}</span> : null}
    </div>
  );
}
