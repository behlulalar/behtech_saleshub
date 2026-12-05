import { useEffect, useRef, useState } from 'react';
import {
  Check,
  Copy,
  ExternalLink,
  Instagram,
  Mail,
  MessageCircle,
  Phone,
  Save,
  Trash2,
} from 'lucide-react';
import type { CustomMessageTemplate, Lead, UserRole } from '../types';
import { api } from '../api';
import { useLocale } from '../i18n/locale';
import {
  buildTemplateVars,
  getMessageTemplates,
  resolveSenderDisplayName,
} from '../messageTemplates';
import {
  fillMessageTemplate,
  toInstagramUrl,
  toMailtoUrl,
  toTelUrl,
  toWhatsAppUrl,
} from '../utils';
import type { MessageTemplateId } from '../messageTemplates';
import AiSuggestMessageButton from './ai/AiSuggestMessageButton';

const CUSTOM_DRAFT_KEY = 'customMessageDraft';
const CUSTOM_VARIABLES = ['hitap', 'yetkili', 'isletme_adi', 'sehir', 'personel_adi'] as const;

function loadCustomDraft(): string {
  try {
    return localStorage.getItem(CUSTOM_DRAFT_KEY) ?? '';
  } catch {
    return '';
  }
}

interface Props {
  leadId: number;
  lead: Pick<Lead, 'isletme_adi' | 'yetkili' | 'sehir' | 'instagram' | 'whatsapp' | 'eposta'>;
  category: string;
  role: UserRole;
  senderDisplayName?: string;
  senderUsername?: string;
}

export default function LeadCommunicationPanel({
  leadId,
  lead,
  category,
  role,
  senderDisplayName,
  senderUsername,
}: Props) {
  const { app } = useLocale();
  const c = app.communication;
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [customDraft, setCustomDraft] = useState(loadCustomDraft);
  const [savedTemplates, setSavedTemplates] = useState<CustomMessageTemplate[]>([]);
  const [activeTemplateId, setActiveTemplateId] = useState<number | null>(null);
  const [templateName, setTemplateName] = useState('');
  const [templateBusy, setTemplateBusy] = useState(false);
  const [templateNotice, setTemplateNotice] = useState<string | null>(null);
  const customRef = useRef<HTMLTextAreaElement>(null);
  const [aiDrafts, setAiDrafts] = useState<Partial<Record<MessageTemplateId, string>>>({});

  const instagramUrl = lead.instagram ? toInstagramUrl(lead.instagram) : null;
  const phone = lead.whatsapp?.trim() || '';
  const telUrl = phone ? toTelUrl(phone) : null;
  const whatsAppUrl = phone ? toWhatsAppUrl(phone) : null;
  const email = lead.eposta?.trim() || '';

  const resolvedSenderName = resolveSenderDisplayName(senderDisplayName, senderUsername);
  const templateVars = buildTemplateVars({
    yetkili: lead.yetkili,
    isletme_adi: lead.isletme_adi,
    sehir: lead.sehir,
    senderDisplayName: resolvedSenderName,
  });

  const { templates, regionLabel } = getMessageTemplates({
    category,
    role,
    sehir: lead.sehir,
    senderDisplayName: resolvedSenderName,
    labels: {
      intro: c.templateIntro,
      followUp: c.templateFollowUp,
      demo: c.templateDemo,
      meeting: c.templateMeeting,
    },
    fallbackBodies: {
      intro: c.templateIntroBody,
      followUp: c.templateFollowUpBody,
      demo: c.templateDemoBody,
      meeting: c.templateMeetingBody,
    },
  });

  useEffect(() => {
    let cancelled = false;
    api
      .getMessageTemplates()
      .then((list) => {
        if (!cancelled) setSavedTemplates(list);
      })
      .catch(() => {
        /* şablon listesi alınamazsa yalnızca yerel taslak çalışır */
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const flashNotice = (text: string) => {
    setTemplateNotice(text);
    window.setTimeout(() => setTemplateNotice(null), 2500);
  };

  const selectTemplate = (tpl: CustomMessageTemplate | null) => {
    setActiveTemplateId(tpl ? tpl.id : null);
    setTemplateName(tpl ? tpl.name : '');
    if (tpl) updateCustomDraft(tpl.body);
  };

  const handleSaveTemplate = async () => {
    const name = templateName.trim();
    const body = customDraft.trim();
    if (!name || !body) return;
    setTemplateBusy(true);
    try {
      if (activeTemplateId !== null) {
        const saved = await api.updateMessageTemplate(activeTemplateId, { name, body });
        setSavedTemplates((prev) =>
          prev.map((t) => (t.id === saved.id ? saved : t)).sort((a, b) => a.name.localeCompare(b.name, 'tr')),
        );
      } else {
        const saved = await api.createMessageTemplate({ name, body });
        setSavedTemplates((prev) => [...prev, saved].sort((a, b) => a.name.localeCompare(b.name, 'tr')));
        setActiveTemplateId(saved.id);
      }
      flashNotice(c.templateSaved);
    } catch {
      flashNotice(c.templateSaveFailed);
    } finally {
      setTemplateBusy(false);
    }
  };

  const handleDeleteTemplate = async (tpl: CustomMessageTemplate) => {
    if (!window.confirm(c.templateDeleteConfirm)) return;
    try {
      await api.deleteMessageTemplate(tpl.id);
      setSavedTemplates((prev) => prev.filter((t) => t.id !== tpl.id));
      if (activeTemplateId === tpl.id) {
        setActiveTemplateId(null);
        setTemplateName('');
      }
      flashNotice(c.templateDeleted);
    } catch {
      flashNotice(c.templateSaveFailed);
    }
  };

  const updateCustomDraft = (value: string) => {
    setCustomDraft(value);
    try {
      localStorage.setItem(CUSTOM_DRAFT_KEY, value);
    } catch {
      /* ignore */
    }
  };

  const insertVariable = (name: string) => {
    const token = `{${name}}`;
    const el = customRef.current;
    const start = el?.selectionStart ?? customDraft.length;
    const end = el?.selectionEnd ?? customDraft.length;
    updateCustomDraft(customDraft.slice(0, start) + token + customDraft.slice(end));
    window.requestAnimationFrame(() => {
      el?.focus();
      el?.setSelectionRange(start + token.length, start + token.length);
    });
  };

  const customMessage = fillMessageTemplate(customDraft, templateVars);
  const waCustom = customMessage && phone ? toWhatsAppUrl(phone, customMessage) : null;

  const customVariant =
    activeTemplateId !== null
      ? savedTemplates.find((t) => t.id === activeTemplateId)?.name || 'Özel taslak'
      : 'Özel taslak';

  /** Gönderilen mesajın sürümünü/metnini kaydeder (aynı mesaj 30 dk içinde bir kez sayılır). */
  const logMessage = async (variant: string, body: string, channel: 'whatsapp' | 'kopya') => {
    try {
      await api.createActivity(
        leadId,
        { activity_type: 'mesaj_gonderildi', description: `Kanal: ${channel}`, activity_date: '' },
        { message_variant: variant, message_body: body, channel },
      );
      flashNotice('Mesaj kaydı eklendi');
    } catch {
      /* kayıt başarısız olsa da kullanıcı akışı bozulmasın */
    }
  };

  const handleCopy = async (id: string, text: string, variant: string) => {
    // Kayıt, pano iznine bağlı olmasın (pano reddedilse de hangi mesajın kullanıldığı kaydedilir)
    void logMessage(variant, text, 'kopya');
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      window.setTimeout(() => setCopiedId((current) => (current === id ? null : current)), 2000);
    } catch {
      /* ignore */
    }
  };

  const openExternal = (url: string) => {
    window.open(url, '_blank', 'noopener,noreferrer');
  };

  const openWhatsAppWithLog = (url: string, variant: string, body: string) => {
    openExternal(url);
    void logMessage(variant, body, 'whatsapp');
  };

  const actions = [
    {
      key: 'whatsapp',
      label: c.whatsapp,
      icon: MessageCircle,
      enabled: !!whatsAppUrl,
      onClick: () => whatsAppUrl && openExternal(whatsAppUrl),
      className: 'border-emerald-200 bg-emerald-50 text-emerald-800 hover:bg-emerald-100',
    },
    {
      key: 'call',
      label: c.call,
      icon: Phone,
      enabled: !!telUrl,
      onClick: () => telUrl && openExternal(telUrl),
      className: 'border-blue-200 bg-blue-50 text-blue-800 hover:bg-blue-100',
    },
    {
      key: 'instagram',
      label: c.instagram,
      icon: Instagram,
      enabled: !!instagramUrl,
      onClick: () => instagramUrl && openExternal(instagramUrl),
      className: 'border-pink-200 bg-pink-50 text-pink-800 hover:bg-pink-100',
    },
    {
      key: 'email',
      label: c.email,
      icon: Mail,
      enabled: true,
      onClick: () => {
        const subject = fillMessageTemplate(c.emailSubject, templateVars);
        openExternal(toMailtoUrl({ email, subject }));
      },
      className: 'border-amber-200 bg-amber-50 text-amber-900 hover:bg-amber-100',
    },
  ];

  const hasAnyChannel = actions.some((action) => action.enabled);

  return (
    <section className="rounded-xl border border-brand-100 bg-brand-50/30 p-4">
      <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-surface-900">
        <MessageCircle size={16} className="text-brand-500" />
        {c.title}
      </h3>

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {actions.map((action) => (
          <button
            key={action.key}
            type="button"
            disabled={!action.enabled}
            onClick={action.onClick}
            className={`flex items-center justify-center gap-2 rounded-lg border px-3 py-2.5 text-sm font-medium transition disabled:cursor-not-allowed disabled:opacity-40 ${action.className}`}
          >
            <action.icon size={16} />
            {action.label}
          </button>
        ))}
      </div>

      {!hasAnyChannel && (
        <p className="mt-2 text-xs text-surface-800/50">{c.unavailable}</p>
      )}

      <div className="mt-4 rounded-xl border border-surface-200 bg-white p-4 sm:p-5">
        <div className="mb-1 flex items-center justify-between gap-2">
          <p className="text-sm font-medium text-surface-900 sm:text-base">{c.customTitle}</p>
          {customDraft ? (
            <button
              type="button"
              onClick={() => updateCustomDraft('')}
              className="inline-flex items-center gap-1 text-xs text-surface-800/60 hover:text-red-600"
            >
              <Trash2 size={14} />
              {c.customClear}
            </button>
          ) : null}
        </div>
        <p className="mb-3 text-xs text-surface-800/55">{c.customHint}</p>
        <div className="mb-3">
          <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-surface-800/45">
            {c.savedTemplates}
          </p>
          <div className="flex flex-wrap items-center gap-1.5">
            {savedTemplates.length === 0 ? (
              <span className="text-xs text-surface-800/45">{c.templateNone}</span>
            ) : (
              savedTemplates.map((tpl) => (
                <span
                  key={tpl.id}
                  className={`inline-flex items-center overflow-hidden rounded-full border text-xs font-medium ${
                    activeTemplateId === tpl.id
                      ? 'border-brand-500 bg-brand-100 text-brand-900'
                      : 'border-surface-200 bg-surface-50 text-surface-800'
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => selectTemplate(tpl)}
                    className="px-2.5 py-1 hover:bg-brand-50"
                  >
                    {tpl.name}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDeleteTemplate(tpl)}
                    className="border-l border-surface-200 px-1.5 py-1 text-surface-800/50 hover:bg-red-50 hover:text-red-600"
                    aria-label={`${c.customClear}: ${tpl.name}`}
                  >
                    <Trash2 size={12} />
                  </button>
                </span>
              ))
            )}
            {activeTemplateId !== null ? (
              <button
                type="button"
                onClick={() => selectTemplate(null)}
                className="rounded-full border border-dashed border-surface-300 px-2.5 py-1 text-xs text-surface-800/60 hover:bg-surface-50"
              >
                + {c.templateNewDraft}
              </button>
            ) : null}
          </div>
        </div>
        <textarea
          ref={customRef}
          value={customDraft}
          onChange={(e) => updateCustomDraft(e.target.value)}
          placeholder={c.customPlaceholder}
          rows={5}
          className="input-field w-full resize-y text-sm"
        />
        <div className="mt-2 flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] font-semibold uppercase tracking-wide text-surface-800/45">
            {c.customVariables}:
          </span>
          {CUSTOM_VARIABLES.map((name) => (
            <button
              key={name}
              type="button"
              onClick={() => insertVariable(name)}
              className="rounded-full border border-brand-200 bg-brand-50 px-2.5 py-0.5 text-xs font-medium text-brand-800 hover:bg-brand-100"
            >
              {`{${name}}`}
            </button>
          ))}
        </div>
        <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-center">
          <input
            type="text"
            value={templateName}
            maxLength={100}
            onChange={(e) => setTemplateName(e.target.value)}
            placeholder={c.templateNamePlaceholder}
            className="input-field w-full text-sm sm:flex-1"
          />
          <button
            type="button"
            onClick={handleSaveTemplate}
            disabled={templateBusy || !templateName.trim() || !customDraft.trim()}
            className="btn-secondary min-h-[40px] justify-center gap-2 px-3 py-2 text-sm disabled:opacity-40 sm:min-h-0"
          >
            <Save size={16} />
            {activeTemplateId !== null ? c.updateTemplate : c.saveTemplate}
          </button>
        </div>
        {templateNotice ? (
          <p className="mt-1.5 text-xs font-medium text-brand-700">{templateNotice}</p>
        ) : null}
        <div className="mt-3 rounded-xl border border-brand-200 bg-brand-50/60 p-4">
          <div className="mb-3 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between sm:gap-3">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-brand-700">
              {c.customPreview}
            </p>
            {customMessage ? (
              <div className="flex w-full flex-wrap gap-2 sm:w-auto sm:justify-end">
                <button
                  type="button"
                  onClick={() => handleCopy('custom', customMessage, customVariant)}
                  className="btn-secondary min-h-[40px] flex-1 justify-center gap-2 px-3 py-2 text-sm sm:min-h-0 sm:flex-none"
                >
                  {copiedId === 'custom' ? <Check size={16} /> : <Copy size={16} />}
                  {copiedId === 'custom' ? c.copied : c.copy}
                </button>
                {waCustom ? (
                  <button
                    type="button"
                    onClick={() => openWhatsAppWithLog(waCustom, customVariant, customMessage)}
                    className="btn-secondary min-h-[40px] flex-1 justify-center gap-2 px-3 py-2 text-sm sm:min-h-0 sm:flex-none"
                  >
                    <ExternalLink size={16} />
                    {c.openWhatsApp}
                  </button>
                ) : null}
              </div>
            ) : null}
          </div>
          <p className="whitespace-pre-wrap text-sm leading-relaxed text-surface-900/85">
            {customMessage || <span className="text-surface-800/40">{c.customEmpty}</span>}
          </p>
        </div>
      </div>

      <div className="mt-4">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <p className="text-xs font-semibold uppercase tracking-wide text-surface-800/50">
            {c.readyMessages}
          </p>
          {regionLabel ? (
            <span className="rounded-full bg-brand-100 px-2.5 py-0.5 text-[11px] font-semibold text-brand-800">
              {regionLabel}
            </span>
          ) : null}
        </div>
        <div className="space-y-4">
          {templates.map((template) => {
            const defaultMessage = fillMessageTemplate(template.body, templateVars);
            const aiMessage = aiDrafts[template.id];
            const defaultCopyId = `${template.id}-template`;
            const aiCopyId = `${template.id}-ai`;
            const waDefault = phone ? toWhatsAppUrl(phone, defaultMessage) : null;
            const waAi = aiMessage && phone ? toWhatsAppUrl(phone, aiMessage) : null;

            const renderBubbleActions = (
              copyId: string,
              text: string,
              waUrl: string | null,
              variant: string,
            ) => (
              <div className="flex w-full flex-wrap gap-2 sm:w-auto sm:justify-end">
                <button
                  type="button"
                  onClick={() => handleCopy(copyId, text, variant)}
                  className="btn-secondary min-h-[40px] flex-1 justify-center gap-2 px-3 py-2 text-sm sm:min-h-0 sm:flex-none sm:px-3 sm:py-2"
                >
                  {copiedId === copyId ? <Check size={16} /> : <Copy size={16} />}
                  {copiedId === copyId ? c.copied : c.copy}
                </button>
                {waUrl ? (
                  <button
                    type="button"
                    onClick={() => openWhatsAppWithLog(waUrl, variant, text)}
                    className="btn-secondary min-h-[40px] flex-1 justify-center gap-2 px-3 py-2 text-sm sm:min-h-0 sm:flex-none sm:px-3 sm:py-2"
                    title={c.openWhatsApp}
                  >
                    <ExternalLink size={16} />
                    {c.openWhatsApp}
                  </button>
                ) : null}
              </div>
            );

            return (
              <div
                key={template.id}
                className="rounded-xl border border-surface-200 bg-white p-4 sm:p-5"
              >
                <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <p className="text-sm font-medium text-surface-900 sm:text-base">{template.label}</p>
                  <AiSuggestMessageButton
                    leadId={leadId}
                    templateId={template.id}
                    onSuggested={(text) =>
                      setAiDrafts((prev) => ({ ...prev, [template.id]: text }))
                    }
                  />
                </div>

                <div className="space-y-3">
                  <div className="rounded-xl border border-surface-200 bg-surface-50/80 p-4 sm:p-4">
                    <div className="mb-3 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between sm:gap-3">
                      <p className="text-[11px] font-semibold uppercase tracking-wide text-surface-800/45">
                        {app.ai.templateDraftLabel}
                      </p>
                      {renderBubbleActions(defaultCopyId, defaultMessage, waDefault, template.label)}
                    </div>
                    <p className="whitespace-pre-wrap text-sm leading-relaxed text-surface-800/80">
                      {defaultMessage}
                    </p>
                  </div>

                  {aiMessage ? (
                    <div className="rounded-xl border border-brand-200 bg-brand-50/60 p-4 sm:p-4">
                      <div className="mb-3 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between sm:gap-3">
                        <p className="text-[11px] font-semibold uppercase tracking-wide text-brand-700">
                          {app.ai.aiDraftLabel}
                        </p>
                        {renderBubbleActions(aiCopyId, aiMessage, waAi, `AI · ${template.label}`)}
                      </div>
                      <p className="whitespace-pre-wrap text-sm leading-relaxed text-surface-900/85">
                        {aiMessage}
                      </p>
                    </div>
                  ) : null}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
