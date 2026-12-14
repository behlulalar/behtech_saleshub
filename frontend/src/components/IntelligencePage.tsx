import AgentsView from './agents/AgentsView';
import OutreachView from './agents/OutreachView';
import CompetitorsView from './agents/CompetitorsView';
import AgentEnrichmentView from './ai/AgentEnrichmentView';
import NvidiaUsageView from './ai/NvidiaUsageView';
import SalesAssistantPage from './ai/SalesAssistantPage';
import type { IntelligenceView } from '../types';

interface Props {
  view: IntelligenceView;
  isOwner: boolean;
  onEditLead: (leadId: number) => void;
}

export default function IntelligencePage({ view, isOwner, onEditLead }: Props) {
  if (!isOwner) {
    return null;
  }

  switch (view) {
    case 'intel-competitors':
      return <CompetitorsView />;
    case 'intel-outreach':
      return <OutreachView />;
    case 'intel-agents':
      return <AgentsView onOpenLead={onEditLead} />;
    case 'intel-assistant':
      return (
        <div className="flex h-full min-h-0 min-w-0 flex-col">
          <SalesAssistantPage />
        </div>
      );
    case 'intel-ai-usage':
      return (
        <div className="min-w-0 space-y-6 max-lg:space-y-4">
          <NvidiaUsageView />
        </div>
      );
    case 'intel-agent':
      return (
        <div className="min-w-0 space-y-6 max-lg:space-y-4">
          <AgentEnrichmentView />
        </div>
      );
    default:
      return null;
  }
}
