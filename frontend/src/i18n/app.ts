import type { AnalyticsView, IntelligenceView } from '../types';
import type { LandingLocale } from './landing';

export interface AppCopy {
  sidebar: {
    dashboard: string;
    tasks: string;
    revenue: string;
    requests: string;
    myRequests: string;
    reports: string;
    leadDiscovery: string;
    analytics: string;
    intelligence: string;
    categories: string;
    noCategoriesOwner: string;
    noCategoriesEmployee: string;
    organization: string;
    settings: string;
    manageCategories: string;
    manageTags: string;
    manageProducts: string;
    manageEmployees: string;
    accountSettings: string;
    expandSection: string;
    collapseSection: string;
    newList: string;
    collapseMenu: string;
    expandMenu: string;
    analyticsItems: Record<AnalyticsView, string>;
    intelligenceItems: Record<IntelligenceView, string>;
  };
  header: {
    logout: string;
    employee: string;
    individual: string;
    accountSettings: string;
    openMenu: string;
    closeMenu: string;
  };
  accountSettings: {
    title: string;
    subtitle: string;
    profileSection: string;
    passwordSection: string;
    username: string;
    email: string;
    companyName: string;
    accountType: string;
    role: string;
    emailStatus: string;
    verified: string;
    unverified: string;
    resendVerification: string;
    resending: string;
    verificationSent: string;
    currentPassword: string;
    newPassword: string;
    confirmPassword: string;
    save: string;
    saving: string;
    saved: string;
    owner: string;
    employee: string;
    company: string;
    individual: string;
    passwordHint: string;
    emailChangeNote: string;
    deleteSection: string;
    deleteWarningOwner: string;
    deleteWarningEmployee: string;
    deletePassword: string;
    confirmUsername: string;
    confirmUsernameHint: string;
    deleteAccount: string;
    deleting: string;
    deleteConfirmOwner: string;
    deleteConfirmEmployee: string;
  };
  views: {
    dashboard: { title: string; description: string };
    tasks: { title: string; description: string };
    revenue: { title: string; description: string };
    reports: { title: string; description: string };
    requests: { title: string; description: string };
    myRequests: { title: string; description: string };
    selectCategory: string;
    customers: string;
    categoryTracking: string;
    categoryReadOnly: string;
    analytics: Record<AnalyticsView, { title: string; description: string }>;
    intelligence: Record<IntelligenceView, { title: string; description: string }>;
  };
  reports: {
    weekly: string;
    monthly: string;
    weeklyDesc: string;
    monthlyDesc: string;
    loading: string;
    loadFailed: string;
    retry: string;
    exportFailed: string;
    downloading: string;
    creating: string;
    csv: string;
    excel: string;
    pdf: string;
    newLeads: string;
    newCustomers: string;
    conversionRate: string;
    funnelEndRate: string;
    periodRevenue: string;
    salesCount: string;
    avgSale: string;
    previousPeriod: string;
    prevPeriod: string;
    nextPeriod: string;
    currentPeriod: string;
    statusBreakdown: string;
    noLeadsThisPeriod: string;
    categorySummary: string;
    noCategoryData: string;
    category: string;
    customer: string;
    periodSales: string;
    business: string;
    city: string;
    amount: string;
    date: string;
  };
  session: {
    idleLogout: string;
  };
  confirm: {
    title: string;
    cancel: string;
    delete: string;
    deleteLead: string;
    deleteEmployee: string;
    deleteCategory: string;
    deleteTag: string;
    deleteAccount: string;
    deleteImportBatch: string;
  };
  common: {
    loading: string;
    edit: string;
    add: string;
    addTask: string;
    days: string;
    daysNoResponse: string;
    last: string;
    noRecords: string;
    newLead: string;
    createRequest: string;
    search: string;
    allStatuses: string;
    allTags: string;
    allPriorities: string;
    allCities: string;
    actions: string;
    contact: string;
    process: string;
    business: string;
    tag: string;
    priority: string;
    status: string;
    page: string;
    previousPage: string;
    nextPage: string;
    importExcel: string;
    filters: string;
    selectAll: string;
    selectLead: string;
    bulkSelected: string;
    bulkPriority: string;
    bulkStatus: string;
    bulkAddTag: string;
    bulkRemoveTag: string;
    bulkApply: string;
    bulkClear: string;
    bulkFailed: string;
  };
  tasks: {
    myTasks: string;
    allTasks: string;
    addPlaceholder: string;
    add: string;
    dueToday: string;
    dueTomorrow: string;
    noDate: string;
    pickDate: string;
    overdue: string;
    today: string;
    tomorrow: string;
    thisWeek: string;
    later: string;
    noDateGroup: string;
    open: string;
    done: string;
    empty: string;
    emptyToday: string;
    emptyDone: string;
    emptyLead: string;
    lateDays: string;
    title: string;
    notes: string;
    notesPlaceholder: string;
    date: string;
    time: string;
    priority: string;
    priorities: Record<'dusuk' | 'orta' | 'yuksek', string>;
    repeat: string;
    recurrences: Record<'none' | 'daily' | 'weekdays' | 'weekly' | 'monthly', string>;
    lead: string;
    save: string;
    cancel: string;
    remove: string;
    removeConfirm: string;
    markDone: string;
    markOpen: string;
    nextCreated: string;
    failed: string;
    leadFollowups: string;
    seeAll: string;
    summaryTitle: string;
    recurringTitle: string;
    recurringEmpty: string;
    linkedTitle: string;
    highPriority: string;
    openTotal: string;
    listView: string;
    newBoard: string;
    boardNamePlaceholder: string;
    personalBoard: string;
    teamBoard: string;
    personalHint: string;
    teamHint: string;
    createBoard: string;
    addCard: string;
    addCardPlaceholder: string;
    addColumn: string;
    columnNamePlaceholder: string;
    rename: string;
    deleteColumn: string;
    deleteColumnBlocked: string;
    archiveBoard: string;
    archiveBoardConfirm: string;
    assignee: string;
    column: string;
    noCards: string;
    moveFailed: string;
  };
  dashboard: {
    loading: string;
    loadFailed: string;
    retry: string;
    title: string;
    subtitle: string;
    totalLeads: string;
    activeFollowUp: string;
    todayTasks: string;
    awaitingReply: string;
    addedThisWeek: string;
    greetingMorning: string;
    greetingDay: string;
    greetingEvening: string;
    sentenceTasks: string;
    sentenceNoTasks: string;
    sentenceUrgent: string;
    sentenceAwaiting: string;
    nextUpTitle: string;
    nextUpEmpty: string;
    nextUpMore: string;
    nextUpLess: string;
    silentFor: string;
    dueToday: string;
    thisWeekTitle: string;
    detailsTitle: string;
    openLead: string;
    noReplyAlert: string;
    noReplyHint: string;
    empty: string;
    emptyNoLeads: string;
    addCategory: string;
    awaitingCustomers: string;
    todayTasksTitle: string;
    noTasksToday: string;
    upcomingFollowUps: string;
    noUpcomingFollowUps: string;
    recentMeetings: string;
    noRecentMeetings: string;
    recentCustomers: string;
    noRecentCustomers: string;
    automationTitle: string;
    noAutomationNotifications: string;
    dailySummaryTitle: string;
    dailyNewLeads: string;
    dailyNewCustomers: string;
    dailySales: string;
    dailyRevenue: string;
    dailyContacts: string;
    dailyContactsByCategory: string;
    dailyContactsEmpty: string;
    contactCount: string;
    dailyDemoSent: string;
    dailyOffers: string;
    dailyNegative: string;
    totalsTitle: string;
    totalsHint: string;
  };
  communication: {
    title: string;
    whatsapp: string;
    call: string;
    instagram: string;
    email: string;
    readyMessages: string;
    copy: string;
    copied: string;
    openWhatsApp: string;
    unavailable: string;
    templateIntro: string;
    templateFollowUp: string;
    templateDemo: string;
    templateMeeting: string;
    templateIntroBody: string;
    templateFollowUpBody: string;
    templateDemoBody: string;
    templateMeetingBody: string;
    emailSubject: string;
    customTitle: string;
    customHint: string;
    customPlaceholder: string;
    customVariables: string;
    customPreview: string;
    customClear: string;
    customEmpty: string;
    savedTemplates: string;
    saveTemplate: string;
    updateTemplate: string;
    templateNamePlaceholder: string;
    templateSaved: string;
    templateDeleted: string;
    templateSaveFailed: string;
    templateDeleteConfirm: string;
    templateNone: string;
    templateEditing: string;
    templateNewDraft: string;
  };
  ai: {
    suggestButton: string;
    suggestLoading: string;
    suggestHint: string;
    suggestFailed: string;
    aiDraftLabel: string;
    templateDraftLabel: string;
    summarizeTitle: string;
    summarizeButton: string;
    summarizeLoading: string;
    summarizeShow: string;
    summarizeHide: string;
    summarizeFailed: string;
    prioritiesTitle: string;
    prioritiesHint: string;
    prioritiesLoading: string;
    prioritiesRefresh: string;
    prioritiesFailed: string;
    prioritiesEmpty: string;
    prioritiesOpenLead: string;
    scoreLabel: string;
    batchScoreTitle: string;
    batchScoreHint: string;
    batchScoreButton: string;
    batchScoreRunning: string;
    batchScoreDone: string;
    batchScoreFailed: string;
    agentTitle: string;
    agentPlaceholder: string;
    agentAsk: string;
    agentRunning: string;
    agentFailed: string;
    proposalsTitle: string;
    proposalsHint: string;
    proposalsEmpty: string;
    proposalsApprove: string;
    proposalsReject: string;
    proposalsQueue: string;
    proposalsQueued: string;
    proposalsActionAccept: string;
    de4ActionsTitle: string;
    de4ActionsHint: string;
    de4ActionsEmpty: string;
    de4ActionsStatusProposed: string;
    de4ActionsSourceDiagnosis: string;
    de4ActionsSuggestedAt: string;
    de4ActionsExecuteSoon: string;
    de4ActionsApprove: string;
    de4ActionsEdit: string;
    de4ActionsCancelAction: string;
    de4ActionsExecute: string;
    de4ActionsExecuting: string;
    de4ActionsExecuted: string;
    de4ActionsFailed: string;
    de4ActionsCancelled: string;
    de4ActionsExpired: string;
    de4ActionsStatusApproved: string;
    de4ActionsConfirmExecuteTitle: string;
    de4ActionsConfirmExecuteBody: string;
    de4ActionsConfirmCancelTitle: string;
    de4ActionsConfirmCancelBody: string;
    de4ActionsConfirmCancel: string;
    de4ActionsConfirmOk: string;
    de4ActionsConfirmCancelOk: string;
    de4ActionsEditTitle: string;
    de4ActionsSave: string;
    de4ActionsFieldNote: string;
    de4ActionsFieldPriority: string;
    de4ActionsFieldStatus: string;
    de4ActionsFieldNoteText: string;
    de4ActionsFieldSeparator: string;
    de4ActionsFieldActivityType: string;
    de4ActionsFieldTitle: string;
    de4ActionsFieldDescription: string;
    de4ActionsGroupCount: string;
    de4ActionsGroupExpand: string;
    de4ActionsGroupCollapse: string;
    de4ActionsActiveTitle: string;
    de4ActionsPastTitle: string;
    de4ActionsPastHint: string;
    de4ActionsPastEmpty: string;
    de4ActionsErrorGeneric: string;
    runHistoryTitle: string;
    runHistoryEmpty: string;
    runHistoryShow: string;
    runHistoryHide: string;
    runTypeBatch: string;
    runTypeAgent: string;
    runStatusDone: string;
    runStatusFailed: string;
    diagnosisInterpretButton: string;
    diagnosisInterpretLoading: string;
    diagnosisInterpretUnavailable: string;
    diagnosisInterpretNotFound: string;
    diagnosisInterpretQuota: string;
    diagnosisInterpretInvalidOutput: string;
    diagnosisInterpretGenericError: string;
    diagnosisInterpretCachedBadge: string;
    diagnosisInterpretSummary: string;
    diagnosisInterpretWhy: string;
    diagnosisInterpretFindings: string;
    diagnosisInterpretActions: string;
    diagnosisInterpretBridgeTitle: string;
    diagnosisInterpretBridgeHint: string;
    diagnosisInterpretBridgeLoading: string;
    diagnosisInterpretBridgeReason: string;
    de4ActionTypeLogActivity: string;
    de4ActionTypeNoteAppend: string;
    de4ActionTypeFollowUp: string;
    de4ActionTypeStatusChange: string;
    de4ActionTypePriorityChange: string;
    diagnosisInterpretConfidence: string;
    diagnosisInterpretHide: string;
    diagnosisInterpretDisabledTitle: string;
    diagnosisInterpretStatusLoading: string;
  };
  salesDiagnoses: {
    title: string;
    subtitle: string;
    loadFailed: string;
    empty: string;
    noLeadPriorityList: string;
    impactDistribution: string;
    impactHigh: string;
    impactMedium: string;
    impactLow: string;
    openLead: string;
    scoreLabel: string;
    daysSuffix: string;
    offerAgeSuffix: string;
    diagnosisModifierSuffix: string;
    viewDetails: string;
    history: string;
    firstSeen: string;
    lastUpdated: string;
    affectedLeads: string;
    currentValue: string;
    previousValue: string;
    change: string;
    syncButton: string;
    syncing: string;
    syncSuccess: string;
    syncFailed: string;
    historyNotFound: string;
    historyEmpty: string;
    historyLoadFailed: string;
    diagnosisStatus: string;
    metricSection: string;
    timeline: string;
    vsPreviousObservation: string;
    durationLabel: string;
    durationDays: string;
    resolvedAt: string;
    noLongerActive: string;
    loadMoreHistory: string;
    closeDetails: string;
    triggerSync: string;
    triggerResolve: string;
    stateNew: string;
    stateActive: string;
    stateImproving: string;
    stateWorsening: string;
    stateResolved: string;
    metricDaysSinceLastContact: string;
    metricPendingOfferAge: string;
    metricDemoToOffer: string;
    metricOfferToWon: string;
    placeholderDash: string;
    trendSection: string;
    trendDirectionNewlyDetected: string;
    trendDirectionWorsening: string;
    trendDirectionImproving: string;
    trendDirectionStable: string;
    trendDirectionResolved: string;
    trendDirectionReopened: string;
    trendLastChange: string;
    trendReasons: string;
    trendActiveDays: string;
    trendReopenCount: string;
    trendWorstPoint: string;
    trendChangeSeverity: string;
    trendChangeMetric: string;
    trendChangeAffected: string;
    trendChangeHighPriority: string;
    reasonSeverityIncreased: string;
    reasonSeverityDecreased: string;
    reasonMetricWorsened: string;
    reasonMetricImproved: string;
    reasonAffectedIncreased: string;
    reasonAffectedDecreased: string;
    reasonHighPriorityIncreased: string;
    reasonHighPriorityDecreased: string;
    reasonLeadSetIncreased: string;
    reasonLeadSetDecreased: string;
    trendNoChanges: string;
    historyAiSection: string;
    historyAiButton: string;
    historyAiLoading: string;
    historyAiCached: string;
    historyAiFailed: string;
    historyAiUnavailable: string;
    historyAiDisclaimer: string;
    historyAiWhatChanged: string;
    historyAiWhyMatters: string;
    historyAiKeyPoints: string;
  };
  companyIntel: {
    title: string;
    subtitle: string;
    refresh: string;
    loadFailed: string;
    period: string;
    newLeads: string;
    newCustomers: string;
    conversion: string;
    awaitingReply: string;
    todayTasks: string;
    totalLeads: string;
    lostStalled: string;
    bestSource: string;
    updatedAt: string;
  };
  chat: {
    title: string;
    subtitle: string;
    pageTitle: string;
    pageSubtitle: string;
    open: string;
    close: string;
    placeholder: string;
    composerPlaceholder: string;
    composerLabel: string;
    send: string;
    sendFailed: string;
    thinking: string;
    emptyHint: string;
    disclaimer: string;
    newChat: string;
    loadFailed: string;
    loadingHistory: string;
    untitled: string;
    toolWorking: string;
    searchChats: string;
    pastChats: string;
    groupToday: string;
    groupYesterday: string;
    groupLast7: string;
    groupOlder: string;
    listFailed: string;
    historyFailed: string;
    archiveChat: string;
    archiveFailed: string;
    retry: string;
    noConversations: string;
    openSidebar: string;
    closeSidebar: string;
    unavailableTitle: string;
    unavailableBody: string;
    suggestionOffer: string;
    suggestionFollowups: string;
    suggestionSales: string;
    suggestionRisk: string;
    suggestionToday: string;
    suggestionCritical: string;
    suggestionPendingOffers: string;
    emptySuggestion1: string;
    emptySuggestion2: string;
    emptySuggestion3: string;
    emptySuggestion4: string;
    welcomeTitle: string;
    welcomeBody: string;
    toolChecking: string;
    toolPreparing: string;
    streamInterrupted: string;
    createFailed: string;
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
    relativeJustNow: string;
    relativeMinutes: string;
    relativeHours: string;
    relativeDays: string;
  };
  leadImport: {
    title: string;
    subtitle: string;
    category: string;
    downloadTemplate: string;
    selectFile: string;
    import: string;
    importing: string;
    close: string;
    success: string;
    partial: string;
    failed: string;
    errorsTitle: string;
    row: string;
    fileHint: string;
    historyTitle: string;
    historyEmpty: string;
    historyFile: string;
    historyCreated: string;
    historyFailed: string;
    historyRemaining: string;
    deleteBatch: string;
    deleteBatchConfirm: string;
    deleteBatchSuccess: string;
  };
  leadDiscovery: {
    title: string;
    subtitle: string;
    city: string;
    cityHint: string;
    district: string;
    districtOptional: string;
    sectorKeyword: string;
    sectorPlaceholder: string;
    category: string;
    radius: string;
    scan: string;
    scanning: string;
    close: string;
    usageRemaining: string;
    usageWarning: string;
    usageLoadFailed: string;
    requiredFields: string;
    categoryRequired: string;
    scanFailed: string;
    quotaTitle: string;
    quotaConfirm: string;
    resultsTitle: string;
    alreadyAdded: string;
    lowDigital: string;
    noAddress: string;
    noPhone: string;
    rating: string;
    selectAll: string;
    deselectAll: string;
    noSelection: string;
    importSelected: string;
    importing: string;
    importSuccess: string;
    subtitleEmployee: string;
    alreadyRequested: string;
    requestSelected: string;
    requesting: string;
    requestSuccess: string;
    importFailed: string;
    discoverLeads: string;
  };
  stats: {
    total: string;
    active: string;
    demo: string;
    customer: string;
  };
  salesFunnel: {
    title: string;
    conversion: string;
  };
  statuses: Record<string, string>;
  priorities: Record<string, string>;
  requestsPage: {
    pending: string;
    approved: string;
    rejected: string;
    all: string;
    statusPending: string;
    statusApproved: string;
    statusRejected: string;
    loading: string;
    emptyOwner: string;
    emptyEmployee: string;
    business: string;
    category: string;
    priority: string;
    status: string;
    submittedAt: string;
    actions: string;
    review: string;
  };
  analyticsPage: {
    loading: string;
    noFunnelData: string;
    stageSuccessRates: string;
    records: string;
    fromPreviousStage: string;
    toNextStage: string;
    withinTotal: string;
    topCity: string;
    sales: string;
    noCityData: string;
    topCategory: string;
    noCategoryData: string;
    topHour: string;
    messages: string;
    noHourData: string;
    topDay: string;
    noDayData: string;
    responseRate: string;
    dailyContactTitle: string;
    dailyContactTotal: string;
    dailyContactHint: string;
    dailyContactEmpty: string;
    dailyContactPeople: string;
    pickDate: string;
  };
  revenue: {
    loading: string;
    notFound: string;
    loadFailed: string;
    retry: string;
    totalRevenue: string;
    thisMonth: string;
    thisYear: string;
    allTime: string;
    avgSale: string;
    salesCount: string;
    monthlyRevenue: string;
    dailyRevenue: string;
    noSalesYet: string;
    categoryRevenue: string;
    noCategorySales: string;
    sales: string;
    recentSales: string;
    noRecentSales: string;
    business: string;
    category: string;
    city: string;
    amount: string;
    date: string;
    offer: string;
    received: string;
    remaining: string;
    year: string;
    month: string;
    allMonths: string;
    previous: string;
    next: string;
    vsPrevious: string;
    emptyHint: string;
    payments: string;
    offered: string;
  };
}

export const appCopy: Record<LandingLocale, AppCopy> = {
  tr: {
    sidebar: {
      dashboard: 'Bugün',
      tasks: 'Görevler',
      revenue: 'Gelir',
      requests: 'Talepler',
      myRequests: 'Taleplerim',
      reports: 'Raporlar',
      leadDiscovery: 'Yeni işletme bul',
      analytics: 'Rakamlar',
      intelligence: 'Asistan',
      categories: 'Müşteriler',
      noCategoriesOwner: 'Kategori eklemek için alttaki butonu kullanın.',
      noCategoriesEmployee: 'Henüz kategori yok.',
      organization: 'Ayarlar',
      settings: 'Ayarlar',
      manageCategories: 'Kategoriler',
      manageTags: 'Etiketler',
      manageProducts: 'Ürünler ve fiyatlar',
      manageEmployees: 'Ekip',
      accountSettings: 'Hesabım',
      expandSection: 'Bölümü aç',
      collapseSection: 'Bölümü kapat',
      newList: 'Yeni liste',
      collapseMenu: 'Menüyü daralt',
      expandMenu: 'Menüyü genişlet',
      analyticsItems: {
        'satis-hunisi': 'Huni',
        'analiz-donusum': 'Dönüşüm',
        'analiz-sehir': 'Şehirler',
        'analiz-kategori': 'Sektörler',
        'analiz-saat': 'Saatler',
        'analiz-gun': 'Günler',
        'analiz-gunluk-iletisim': 'Günlük iletişim',
        'analiz-mesaj-surumleri': 'Mesaj sürümleri',
      },
      intelligenceItems: {
        'intel-overview': 'Şirket özeti',
        'intel-diagnoses': 'Neler aksıyor',
        'intel-actions': 'Önerilen işler',
        'intel-assistant': 'Sohbet',
        'intel-ai-usage': 'Yapay zekâ bağlantısı',
        'intel-agent': 'Araştırmacı',
        'intel-agents': 'Ajanlar',
      },
    },
    header: {
      logout: 'Çıkış',
      employee: 'Personel',
      individual: 'Bireysel',
      accountSettings: 'Hesap Ayarları',
      openMenu: 'Menüyü aç',
      closeMenu: 'Menüyü kapat',
    },
    accountSettings: {
      title: 'Hesap Ayarları',
      subtitle: 'Profil bilgilerinizi ve şifrenizi yönetin',
      profileSection: 'Profil',
      passwordSection: 'Şifre Değiştir',
      username: 'Kullanıcı Adı',
      email: 'E-posta',
      companyName: 'Şirket Adı',
      accountType: 'Hesap Türü',
      role: 'Rol',
      emailStatus: 'E-posta Durumu',
      verified: 'Doğrulandı',
      unverified: 'Doğrulanmadı',
      resendVerification: 'Doğrulama mailini tekrar gönder',
      resending: 'Gönderiliyor...',
      verificationSent: 'Doğrulama e-postası gönderildi.',
      currentPassword: 'Mevcut Şifre',
      newPassword: 'Yeni Şifre',
      confirmPassword: 'Yeni Şifre (Tekrar)',
      save: 'Kaydet',
      saving: 'Kaydediliyor...',
      saved: 'Ayarlar kaydedildi.',
      owner: 'Hesap Sahibi',
      employee: 'Personel',
      company: 'Şirket',
      individual: 'Bireysel',
      passwordHint: 'Şifre değiştirmek istemiyorsanız bu alanları boş bırakın.',
      emailChangeNote: 'E-posta değişirse yeni adrese doğrulama maili gönderilir.',
      deleteSection: 'Hesabı Sil',
      deleteWarningOwner:
        'Hesabınızı sildiğinizde tüm müşteri kayıtları, kategoriler, etiketler, personel hesapları ve diğer verileriniz kalıcı olarak silinir. Bu işlem geri alınamaz.',
      deleteWarningEmployee:
        'Hesabınızı sildiğinizde oturumunuz kapanır ve hesabınıza bağlı veriler kalıcı olarak silinir. Bu işlem geri alınamaz.',
      deletePassword: 'Şifreniz',
      confirmUsername: 'Kullanıcı adınızı yazın',
      confirmUsernameHint: 'Onaylamak için kullanıcı adınızı tam olarak yazın.',
      deleteAccount: 'Hesabımı Sil',
      deleting: 'Siliniyor...',
      deleteConfirmOwner:
        'Hesabınızı ve tüm organizasyon verilerinizi kalıcı olarak silmek istediğinize emin misiniz?',
      deleteConfirmEmployee: 'Hesabınızı kalıcı olarak silmek istediğinize emin misiniz?',
    },
    views: {
      dashboard: {
        title: 'Bugün',
        description: 'Sıradaki işlerin ve haftanın rakamları',
      },
      tasks: {
        title: 'Görevler',
        description: 'Kendi yapılacakların; tekrarlayan işler ve müşteriye bağlı görevler',
      },
      revenue: {
        title: 'Rakamlar',
        description: 'Alınan ödemeler; aylara, tekliflere ve sektörlere göre',
      },
      reports: {
        title: 'Rakamlar',
        description: 'Haftalık ve aylık özet; CSV, Excel ya da PDF olarak indir',
      },
      requests: {
        title: 'Talepler',
        description: 'Ekibinin gönderdiği talepler; onayla ya da reddet',
      },
      myRequests: {
        title: 'Taleplerim',
        description: 'Gönderdiğin taleplerin durumu',
      },
      selectCategory: 'Kategori seçin',
      customers: 'Müşteriler',
      categoryTracking: 'İşletmeler ve görüşme durumları',
      categoryReadOnly: 'İşletmeleri gör; değişiklik için talep gönder',
      analytics: {
        'satis-hunisi': {
          title: 'Rakamlar',
          description: 'Kaç işletme hangi aşamaya kadar geldi',
        },
        'analiz-donusum': {
          title: 'Rakamlar',
          description: 'Her aşamadan bir sonrakine geçme oranı',
        },
        'analiz-sehir': {
          title: 'Rakamlar',
          description: 'Hangi şehirde daha çok satış çıkıyor',
        },
        'analiz-kategori': {
          title: 'Rakamlar',
          description: 'Hangi sektör daha iyi dönüyor',
        },
        'analiz-saat': {
          title: 'Rakamlar',
          description: 'Mesajlara en çok hangi saatlerde dönülüyor',
        },
        'analiz-gun': {
          title: 'Rakamlar',
          description: 'Haftanın en verimli günleri',
        },
        'analiz-gunluk-iletisim': {
          title: 'Rakamlar',
          description: 'Seçtiğin gün hangi sektörde kaç kişiyle konuşuldu',
        },
        'analiz-mesaj-surumleri': {
          title: 'Rakamlar',
          description: 'Hangi mesaj daha çok ilerletti, olumsuzlar neden olumsuz',
        },
      },
      intelligence: {
        'intel-overview': {
          title: 'Asistan',
          description: 'Şirketin genel durumu ve bugün önce aranacaklar',
        },
        'intel-diagnoses': {
          title: 'Asistan',
          description: 'Satışın nerede tıkandığı ve ne yapılabileceği',
        },
        'intel-actions': {
          title: 'Asistan',
          description: 'Asistanın önerdiği işler; onaylarsan uygulanır',
        },
        'intel-assistant': {
          title: 'Asistan',
          description: 'Müşterilerin ve satışların hakkında soru sor',
        },
        'intel-ai-usage': {
          title: 'Yapay zekâ bağlantısı',
          description: 'Bağlantı durumu, deneme ve kullanım kayıtları',
        },
        'intel-agent': {
          title: 'Asistan',
          description: 'Henüz aranmamış işletmelerin web sitesini, Instagram\'ını ve randevu sistemini tarar',
        },
        'intel-agents': {
          title: 'Asistan',
          description: 'Ajanların bulduğu öneriler: kaynağına bak, onayla, düzelt ya da reddet',
        },
      },
    },
    reports: {
      weekly: 'Haftalık Rapor',
      monthly: 'Aylık Rapor',
      weeklyDesc: 'Haftalık satış performansını, yeni kayıtları ve dönüşüm oranlarını özetler.',
      monthlyDesc: 'Aylık müşteri kazanımı, dönüşüm oranları ve kategori performansını gösterir.',
      loading: 'Rapor yükleniyor...',
      loadFailed: 'Rapor verisi alınamadı.',
      retry: 'Tekrar dene',
      exportFailed: 'Dışa aktarma başarısız',
      downloading: 'İndiriliyor...',
      creating: 'Oluşturuluyor...',
      csv: 'CSV',
      excel: 'Excel',
      pdf: 'PDF Rapor',
      newLeads: 'Yeni Kayıt',
      newCustomers: 'Yeni Müşteri',
      conversionRate: 'Dönüşüm Oranı',
      funnelEndRate: 'Huni sonuç oranı',
      periodRevenue: 'Dönem Geliri',
      salesCount: 'satış',
      avgSale: 'Ort.',
      previousPeriod: 'Önceki dönem',
      prevPeriod: 'Önceki dönem',
      nextPeriod: 'Sonraki dönem',
      currentPeriod: 'Bu dönem',
      statusBreakdown: 'Durum Dağılımı',
      noLeadsThisPeriod: 'Bu dönemde yeni kayıt yok.',
      categorySummary: 'Kategori Özeti',
      noCategoryData: 'Kategori verisi yok.',
      category: 'Kategori',
      customer: 'Müşteri',
      periodSales: 'Dönem Satışları',
      business: 'İşletme',
      city: 'Şehir',
      amount: 'Tutar',
      date: 'Tarih',
    },
    session: {
      idleLogout: '{minutes} dakika boyunca işlem yapılmadığı için oturumunuz kapatıldı.',
    },
    confirm: {
      title: 'Emin misiniz?',
      cancel: 'İptal',
      delete: 'Sil',
      deleteLead: '"{name}" kaydını silmek istediğinize emin misiniz? Bu işlem geri alınamaz.',
      deleteEmployee: '"{name}" personelini silmek istediğinize emin misiniz?',
      deleteCategory: '"{name}" kategorisini silmek istediğinize emin misiniz? İçindeki müşteri kayıtları da silinir.',
      deleteTag: '"{name}" etiketini silmek istediğinize emin misiniz?',
      deleteAccount: 'Hesabı Sil',
      deleteImportBatch: 'İçe Aktarmayı Sil',
    },
    common: {
      loading: 'Yükleniyor...',
      edit: 'Düzenle',
      add: 'Ekle',
      addTask: 'Görev Ekle',
      days: 'gün',
      daysNoResponse: 'gün cevap yok',
      last: 'Son',
      noRecords: 'Henüz kayıt yok.',
      newLead: 'Yeni',
      createRequest: 'Talep Oluştur',
      search: 'Ara...',
      allStatuses: 'Tüm Durumlar',
      allTags: 'Tüm Etiketler',
      allPriorities: 'Tüm Öncelikler',
      allCities: 'Tüm Şehirler',
      actions: 'İşlem',
      contact: 'İletişim',
      process: 'Süreç',
      business: 'İşletme',
      tag: 'Etiket',
      priority: 'Öncelik',
      status: 'Durum',
      page: 'Sayfa {page} / {total}',
      previousPage: 'Önceki',
      nextPage: 'Sonraki',
      importExcel: 'Excel',
      filters: 'Filtreler',
      selectAll: 'Sayfadaki tüm kayıtları seç',
      selectLead: 'Kaydı seç',
      bulkSelected: '{count} kayıt seçildi',
      bulkPriority: 'Öncelik değiştir',
      bulkStatus: 'Durum değiştir',
      bulkAddTag: 'Etiket ekle',
      bulkRemoveTag: 'Etiket kaldır',
      bulkApply: 'Uygula',
      bulkClear: 'Seçimi temizle',
      bulkFailed: 'Toplu güncelleme yapılamadı.',
    },
    tasks: {
      myTasks: 'Yapılacaklarım',
      allTasks: 'Tüm görevler',
      addPlaceholder: 'Yeni görev yaz, Enter’a bas',
      add: 'Ekle',
      dueToday: 'Bugün',
      dueTomorrow: 'Yarın',
      noDate: 'Tarihsiz',
      pickDate: 'Tarih seç',
      overdue: 'Gecikmiş',
      today: 'Bugün',
      tomorrow: 'Yarın',
      thisWeek: 'Önümüzdeki 7 gün',
      later: 'Daha sonra',
      noDateGroup: 'Tarihsiz',
      open: 'Açık',
      done: 'Tamamlanan',
      empty: 'Açık görevin yok. Yukarıya yazıp Enter’a basarak ekleyebilirsin.',
      emptyToday: 'Bugün için görev yok.',
      emptyDone: 'Henüz tamamlanan görev yok.',
      emptyLead: 'Bu müşteriyle ilgili görev yok.',
      lateDays: '{days} gün gecikti',
      title: 'Başlık',
      notes: 'Not',
      notesPlaceholder: 'Ayrıntı ekle (isteğe bağlı)',
      date: 'Tarih',
      time: 'Saat',
      priority: 'Öncelik',
      priorities: { dusuk: 'Düşük', orta: 'Orta', yuksek: 'Yüksek' },
      repeat: 'Tekrar',
      recurrences: { none: 'Tekrar yok', daily: 'Her gün', weekdays: 'Hafta içi her gün', weekly: 'Her hafta', monthly: 'Her ay' },
      lead: 'Müşteri',
      save: 'Kaydet',
      cancel: 'Vazgeç',
      remove: 'Kaldır',
      removeConfirm: 'Bu görev kaldırılsın mı?',
      markDone: 'Tamamlandı olarak işaretle',
      markOpen: 'Yeniden aç',
      nextCreated: 'Sonraki tekrar: {date}',
      failed: 'İşlem yapılamadı, tekrar dene.',
      leadFollowups: 'Müşteri takipleri',
      seeAll: 'Tüm görevler',
      summaryTitle: 'Özet',
      recurringTitle: 'Tekrarlayan işler',
      recurringEmpty: 'Tekrarlayan görev yok. Bir görevi açıp “Tekrar” seçebilirsin.',
      linkedTitle: 'Müşteriye bağlı',
      highPriority: 'Yüksek öncelik',
      openTotal: 'Açık görev',
      listView: 'Liste',
      newBoard: 'Yeni pano',
      boardNamePlaceholder: 'Pano adı (ör. Satış süreci, X müşterisi kurulumu)',
      personalBoard: 'Kişisel',
      teamBoard: 'Ekip',
      personalHint: 'Yalnızca sen görürsün',
      teamHint: 'Ekipteki herkes görür ve kart ekler',
      createBoard: 'Pano oluştur',
      addCard: 'Kart ekle',
      addCardPlaceholder: 'Kart başlığı, Enter',
      addColumn: 'Sütun ekle',
      columnNamePlaceholder: 'Sütun adı',
      rename: 'Yeniden adlandır',
      deleteColumn: 'Sütunu sil',
      deleteColumnBlocked: 'Sütunda kart var; önce kartları taşı.',
      archiveBoard: 'Panoyu arşivle',
      archiveBoardConfirm: 'Pano arşivlensin mi? Kartlar kaybolmaz, Liste görünümünde kalır.',
      assignee: 'Atanan',
      column: 'Sütun',
      noCards: 'Kart yok',
      moveFailed: 'Kart taşınamadı, tekrar dene.',
    },
    dashboard: {
      loading: 'Yükleniyor...',
      loadFailed: 'Bugünün verileri yüklenemedi.',
      retry: 'Tekrar dene',
      title: 'Bugün',
      subtitle: 'Sıradaki işlerin ve haftanın rakamları',
      totalLeads: 'Toplam işletme',
      activeFollowUp: 'Takipte',
      todayTasks: 'Bugünkü işler',
      awaitingReply: 'Cevap bekleyen',
      addedThisWeek: 'Bu hafta eklenen',
      greetingMorning: 'Günaydın',
      greetingDay: 'İyi günler',
      greetingEvening: 'İyi akşamlar',
      sentenceTasks: 'Bugün {count} iş var.',
      sentenceNoTasks: 'Bugün için planlanmış iş yok.',
      sentenceUrgent: 'En acili {name}: {days} gündür ses yok.',
      sentenceAwaiting: '{count} işletme {days} günden uzun süredir cevap vermiyor.',
      nextUpTitle: 'Sıradaki işler',
      nextUpEmpty: 'Sırada iş yok. Yeni bir görev ekleyebilir ya da bir listeden işletme seçebilirsin.',
      nextUpMore: '{count} iş daha',
      nextUpLess: 'Daha az göster',
      silentFor: '{days} gündür sessiz',
      dueToday: 'bugün',
      thisWeekTitle: 'Bu hafta',
      detailsTitle: 'Ayrıntılar',
      openLead: 'Aç',
      noReplyAlert: '{count} müşteri {days} gündür cevap vermiyor',
      noReplyHint: 'Bu müşterilere takip mesajı göndermeyi veya durumlarını güncellemeyi unutmayın.',
      empty: 'Henüz kayıt yok. Bir kategori oluşturup müşteri ekleyerek başlayın.',
      emptyNoLeads: 'Henüz müşteri kaydı yok. Görev ekleyerek veya kategorilerden müşteri ekleyerek başlayın.',
      addCategory: 'Kategori Ekle',
      awaitingCustomers: 'Cevap bekleyenler',
      todayTasksTitle: 'Bugünkü işler',
      noTasksToday: 'Bugün için planlanmış görev yok',
      upcomingFollowUps: 'Yaklaşan takipler',
      noUpcomingFollowUps: 'Yaklaşan takip bulunmuyor',
      recentMeetings: 'Son görüşmeler',
      noRecentMeetings: 'Henüz görüşme kaydı yok',
      recentCustomers: 'Son müşteriler',
      noRecentCustomers: 'Henüz müşteri kaydı yok',
      automationTitle: 'Hatırlatmalar',
      noAutomationNotifications: 'Şu an hatırlatma yok',
      dailySummaryTitle: 'Bugün yapılanlar',
      dailyNewLeads: 'Yeni kayıt',
      dailyNewCustomers: 'Yeni müşteri',
      dailySales: 'Satış',
      dailyRevenue: 'Gelir',
      dailyContacts: 'İletişime geçilen',
      dailyContactsByCategory: 'Kategori bazında bugünkü iletişim',
      dailyContactsEmpty: 'Bugün için kayıtlı iletişim yok. İlk mesaj tarihi veya aktivite ekleyin.',
      contactCount: 'kişi',
      dailyDemoSent: 'Demo gönderilen',
      dailyOffers: 'Teklif verilen',
      dailyNegative: 'Olumsuz olan',
      totalsTitle: 'Toplam (şu an bu durumda)',
      totalsHint: 'Bugün yapılan işlemler üstte, o durumdaki toplam müşteri sayısı altta.',
    },
    communication: {
      title: 'İletişim Yönetimi',
      whatsapp: 'WhatsApp',
      call: 'Ara',
      instagram: 'Instagram',
      email: 'E-posta',
      readyMessages: 'Hazır Mesajlar',
      copy: 'Kopyala',
      copied: 'Kopyalandı',
      openWhatsApp: 'WhatsApp',
      unavailable: 'Bu kanal için bilgi yok',
      templateIntro: 'İlk tanışma',
      templateFollowUp: 'Takip mesajı',
      templateDemo: 'Demo bildirimi',
      templateMeeting: 'Görüşme teklifi',
      templateIntroBody:
        'Merhaba {yetkili}, ben BehTech ekibinden. {isletme_adi} için dijital çözümlerimiz hakkında kısaca bilgi paylaşmak isterim. Uygun olduğunuz bir zamanda yazabilir misiniz?',
      templateFollowUpBody:
        'Merhaba {yetkili}, {isletme_adi} için daha önce ilettiğimiz mesaja istinaden kısa bir dönüş alabilir miyiz? Size uygun bir zamanı paylaşırsanız sevinirim.',
      templateDemoBody:
        'Merhaba {yetkili}, {isletme_adi} için hazırladığımız demo/linki paylaşıyorum. İnceledikten sonra geri bildiriminizi almak isteriz.',
      templateMeetingBody:
        'Merhaba {yetkili}, {isletme_adi} için kısa bir online görüşme planlayabilir miyiz? Size en uygun gün ve saati yazarsanız hemen ayarlayalım.',
      emailSubject: '{isletme_adi} — BehTech Sales Hub',
      customTitle: 'Kendi mesajını yaz',
      customHint: 'Mesajı düzenle; değişkenler bu kişiye göre otomatik dolar. Yazdığın metin bir sonraki lead için de saklanır.',
      customPlaceholder: 'Merhaba {hitap}, {isletme_adi} için…',
      customVariables: 'Değişken ekle',
      customPreview: 'Bu kişi için önizleme',
      customClear: 'Temizle',
      customEmpty: 'Önizleme için bir mesaj yaz',
      savedTemplates: 'Kayıtlı şablonlarım',
      saveTemplate: 'Şablon olarak kaydet',
      updateTemplate: 'Şablonu güncelle',
      templateNamePlaceholder: 'Şablon adı (örn. Fiyat teklifi)',
      templateSaved: 'Şablon kaydedildi',
      templateDeleted: 'Şablon silindi',
      templateSaveFailed: 'Şablon kaydedilemedi',
      templateDeleteConfirm: 'Bu şablon silinsin mi?',
      templateNone: 'Henüz kayıtlı şablonun yok',
      templateEditing: 'Düzenleniyor',
      templateNewDraft: 'Yeni şablon',
    },
    ai: {
      suggestButton: 'AI öner',
      suggestLoading: 'Öneriliyor…',
      suggestHint: 'Lead bağlamına göre mesaj taslağı (yapay zeka)',
      suggestFailed: 'Öneri alınamadı',
      aiDraftLabel: 'AI taslağı',
      templateDraftLabel: 'Hazır şablon',
      summarizeTitle: 'AI lead özeti',
      summarizeButton: 'Özet oluştur',
      summarizeLoading: 'Özetleniyor…',
      summarizeShow: 'Göster',
      summarizeHide: 'Gizle',
      summarizeFailed: 'Özet alınamadı',
      prioritiesTitle: 'Bugün önce ara (AI)',
      prioritiesHint:
        'Lead detayındaki “AI lead özeti”nden farklıdır. Liste gün içinde sabit kalır; yenilemek için butona basın.',
      prioritiesLoading: 'Liste hazırlanıyor…',
      prioritiesRefresh: 'Listeyi yenile',
      prioritiesFailed: 'Öncelik listesi alınamadı',
      prioritiesEmpty: 'Şu an öncelikli lead yok.',
      prioritiesOpenLead: 'Lead detayını aç',
      scoreLabel: 'Skor',
      batchScoreTitle: 'Toplu skor güncelleme',
      batchScoreHint:
        'Tüm lead’lerin takip skorunu yeniden hesaplar. Her gece 02:00’de otomatik güncellenir.',
      batchScoreButton: 'Skorları güncelle',
      batchScoreRunning: 'Güncelleniyor…',
      batchScoreDone: 'Tamamlandı: {count} lead skorlandı.',
      batchScoreFailed: 'Toplu güncelleme başarısız',
      agentTitle: 'Satış asistanı (sınırlı)',
      agentPlaceholder: 'Örn: Bu hafta hangi lead’lere öncelik vermeliyim?',
      agentAsk: 'Sor',
      agentRunning: 'Yanıt hazırlanıyor…',
      agentFailed: 'Asistan yanıt veremedi',
      proposalsTitle: 'Onay bekleyen AI aksiyonları',
      proposalsHint:
        'Onayla: takip planlanır ve aktiviteye yazılır. Reddet: öneri kuyruktan kalkar.',
      proposalsEmpty: 'Bekleyen onay yok.',
      proposalsApprove: 'Onayla',
      proposalsReject: 'Reddet',
      proposalsQueue: 'Onaya gönder',
      proposalsQueued: 'Onay kuyruğuna eklendi',
      proposalsActionAccept: 'Öncelik planını uygula',
      de4ActionsTitle: 'AI aksiyon önerileri (DE-4)',
      de4ActionsHint: 'Onay sonrası yalnızca seçili aksiyonlar CRM\'e yazılır (v1: aktivite kaydı).',
      de4ActionsEmpty: 'Gösterilecek DE-4 aksiyonu yok.',
      de4ActionsStatusProposed: 'Önerildi',
      de4ActionsSourceDiagnosis: 'Kaynak teşhis',
      de4ActionsSuggestedAt: 'Önerildiği tarih',
      de4ActionsExecuteSoon: 'Bu tür henüz uygulanamaz',
      de4ActionsApprove: 'Onayla',
      de4ActionsEdit: 'Düzenle',
      de4ActionsCancelAction: 'İptal',
      de4ActionsExecute: 'Uygula',
      de4ActionsExecuting: 'Uygulanıyor…',
      de4ActionsExecuted: 'Uygulandı',
      de4ActionsFailed: 'Başarısız',
      de4ActionsCancelled: 'İptal',
      de4ActionsExpired: 'Süresi doldu',
      de4ActionsStatusApproved: 'Onaylandı',
      de4ActionsConfirmExecuteTitle: 'Aksiyonu uygula',
      de4ActionsConfirmExecuteBody:
        'Bu aksiyon lead kaydında onayladığınız değişikliği uygular. Devam etmek istediğinize emin misiniz?',
      de4ActionsConfirmCancelTitle: 'Aksiyonu iptal et',
      de4ActionsConfirmCancelBody: 'Bu aksiyonu iptal etmek istediğinize emin misiniz?',
      de4ActionsConfirmCancel: 'Vazgeç',
      de4ActionsConfirmOk: 'Evet, uygula',
      de4ActionsConfirmCancelOk: 'Evet, iptal et',
      de4ActionsEditTitle: 'Aksiyonu düzenle',
      de4ActionsSave: 'Kaydet',
      de4ActionsFieldNote: 'Not',
      de4ActionsFieldPriority: 'Öncelik',
      de4ActionsFieldStatus: 'Durum',
      de4ActionsFieldNoteText: 'Not metni',
      de4ActionsFieldSeparator: 'Ayırıcı',
      de4ActionsFieldActivityType: 'Aktivite türü',
      de4ActionsFieldTitle: 'Başlık',
      de4ActionsFieldDescription: 'Açıklama',
      de4ActionsGroupCount: '{count} öneri',
      de4ActionsGroupExpand: 'İncele',
      de4ActionsGroupCollapse: 'Gizle',
      de4ActionsActiveTitle: 'Aktif aksiyonlar',
      de4ActionsPastTitle: 'Geçmiş aktiviteler',
      de4ActionsPastHint: 'Uygulanan, iptal edilen veya başarısız aksiyonlar.',
      de4ActionsPastEmpty: 'Henüz geçmiş aksiyon yok.',
      de4ActionsErrorGeneric: 'İşlem tamamlanamadı. Lütfen tekrar deneyin.',
      runHistoryTitle: 'Son AI işleri',
      runHistoryEmpty: 'Henüz kayıtlı run yok.',
      runHistoryShow: 'Listeyi göster',
      runHistoryHide: 'Listeyi gizle',
      runTypeBatch: 'Toplu skor',
      runTypeAgent: 'Asistan',
      runStatusDone: 'Tamamlandı',
      runStatusFailed: 'Başarısız',
      diagnosisInterpretButton: 'AI Yorumu',
      diagnosisInterpretLoading: 'AI yorumu hazırlanıyor…',
      diagnosisInterpretUnavailable: 'AI yorumu şu anda kullanılamıyor.',
      diagnosisInterpretNotFound: 'Bu teşhis artık mevcut değil.',
      diagnosisInterpretQuota: 'AI kullanım kotası dolmuş.',
      diagnosisInterpretInvalidOutput:
        'AI yorumu oluşturulamadı. Teşhis verileri yine kullanılabilir.',
      diagnosisInterpretGenericError: 'AI yorumu oluşturulurken bir hata oluştu.',
      diagnosisInterpretCachedBadge: 'Önbellekten',
      diagnosisInterpretSummary: 'Özet',
      diagnosisInterpretWhy: 'Neden önemli?',
      diagnosisInterpretFindings: 'Öne çıkan bulgular',
      diagnosisInterpretActions: 'Önerilen aksiyonlar',
      diagnosisInterpretBridgeTitle: 'Önerilen aksiyon (DE-4)',
      diagnosisInterpretBridgeHint:
        'Onay sonrası «Uygula» ile CRM\'e yazılır. AI otomatik işlem yapmaz.',
      diagnosisInterpretBridgeLoading: 'Aksiyonlar yükleniyor…',
      diagnosisInterpretBridgeReason: 'Neden',
      de4ActionTypeLogActivity: 'Takip aktivitesi oluştur',
      de4ActionTypeNoteAppend: 'Lead notuna ekle',
      de4ActionTypeFollowUp: 'Takip görevi',
      de4ActionTypeStatusChange: 'Durum değişikliği',
      de4ActionTypePriorityChange: 'Öncelik değişikliği',
      diagnosisInterpretConfidence: 'Güven seviyesi',
      diagnosisInterpretHide: 'Yorumu gizle',
      diagnosisInterpretDisabledTitle: 'AI yorumu şu anda kullanılamıyor',
      diagnosisInterpretStatusLoading: 'AI durumu kontrol ediliyor…',
    },
    salesDiagnoses: {
      title: 'Satış teşhisleri',
      subtitle:
        'Kurallara dayalı öncelik listesi.',
      loadFailed: 'Teşhisler yüklenemedi',
      empty: 'Şu an tetiklenen teşhis yok — veriler normal görünüyor.',
      noLeadPriorityList: 'Bu teşhis için lead bazlı öncelik listesi yok.',
      impactDistribution: 'Öncelik dağılımı:',
      impactHigh: 'yüksek',
      impactMedium: 'orta',
      impactLow: 'düşük',
      openLead: 'Aç',
      scoreLabel: 'Skor',
      daysSuffix: 'gün',
      offerAgeSuffix: 'teklif',
      diagnosisModifierSuffix: 'teşhis',
      viewDetails: 'Detayları Gör',
      history: 'Geçmiş',
      firstSeen: 'İlk Görülme',
      lastUpdated: 'Son Güncelleme',
      affectedLeads: 'Etkilenen işletme',
      currentValue: 'Mevcut Değer',
      previousValue: 'Önceki Değer',
      change: 'Değişim',
      syncButton: 'Teşhisleri Güncelle',
      syncing: 'Güncelleniyor',
      syncSuccess: 'Teşhis geçmişi güncellendi.',
      syncFailed: 'Teşhisler güncellenemedi.',
      historyNotFound: 'Bu teşhis için geçmiş bulunamadı.',
      historyEmpty: 'Bu teşhis için henüz geçmiş verisi bulunmuyor.',
      historyLoadFailed: 'Geçmiş yüklenemedi.',
      diagnosisStatus: 'Teşhis durumu',
      metricSection: 'Metrik',
      timeline: 'Geçmiş zaman çizelgesi',
      vsPreviousObservation: 'Önceki gözleme göre',
      durationLabel: 'Devam süresi',
      durationDays: '{n} gün',
      resolvedAt: 'Çözülme',
      noLongerActive: 'Bu teşhis artık aktif değil.',
      loadMoreHistory: 'Daha fazla',
      closeDetails: 'Kapat',
      triggerSync: 'Senkron',
      triggerResolve: 'Çözüm',
      stateNew: 'Yeni',
      stateActive: 'Aktif',
      stateImproving: 'İyileşiyor',
      stateWorsening: 'Kötüleşiyor',
      stateResolved: 'Çözüldü',
      metricDaysSinceLastContact: 'Son iletişimden bu yana (gün)',
      metricPendingOfferAge: 'Bekleyen teklif yaşı (gün)',
      metricDemoToOffer: 'Demo → teklif dönüşümü',
      metricOfferToWon: 'Teklif → kazanma dönüşümü',
      placeholderDash: '—',
      trendSection: 'Trend özeti',
      trendDirectionNewlyDetected: 'İlk kez görüldü',
      trendDirectionWorsening: 'Kötüleşiyor',
      trendDirectionImproving: 'İyileşiyor',
      trendDirectionStable: 'Stabil',
      trendDirectionResolved: 'Çözüldü',
      trendDirectionReopened: 'Tekrar ortaya çıktı',
      trendLastChange: 'Son değişiklik',
      trendReasons: 'Neden',
      trendActiveDays: 'Aktif süre',
      trendReopenCount: 'Tekrar açılma',
      trendWorstPoint: 'En kötü nokta',
      trendChangeSeverity: 'Önem: {from} → {to}',
      trendChangeMetric: '{metric}: {from} → {to}',
      trendChangeAffected: 'Etkilenen lead: {from} → {to}',
      trendChangeHighPriority: 'Yüksek öncelik: {from} → {to}',
      reasonSeverityIncreased: 'Önem seviyesi arttı',
      reasonSeverityDecreased: 'Önem seviyesi azaldı',
      reasonMetricWorsened: 'Temel metrik kötüleşti',
      reasonMetricImproved: 'Temel metrik iyileşti',
      reasonAffectedIncreased: 'Etkilenen lead sayısı arttı',
      reasonAffectedDecreased: 'Etkilenen lead sayısı azaldı',
      reasonHighPriorityIncreased: 'Yüksek öncelikli lead sayısı arttı',
      reasonHighPriorityDecreased: 'Yüksek öncelikli lead sayısı azaldı',
      reasonLeadSetIncreased: 'Etkilenen lead kümesi büyüdü',
      reasonLeadSetDecreased: 'Etkilenen lead kümesi küçüldü',
      trendNoChanges: 'Son gözlemde ölçülebilir değişiklik yok.',
      historyAiSection: 'Geçmiş AI yorumu',
      historyAiButton: 'Geçmişi AI ile Yorumla',
      historyAiLoading: 'Geçmiş yorumlanıyor…',
      historyAiCached: 'Önceki AI yorumu',
      historyAiFailed: 'Geçmiş yorumu oluşturulamadı.',
      historyAiUnavailable: 'Geçmiş AI yorumu şu an kullanılamıyor.',
      historyAiDisclaimer:
        'Bu yorum teşhisin geçmiş verilerine dayanır. Teşhis durumunu veya aksiyonları değiştirmez.',
      historyAiWhatChanged: 'Ne değişti',
      historyAiWhyMatters: 'Neden önemli',
      historyAiKeyPoints: 'Öne çıkanlar',
    },
    companyIntel: {
      title: 'Şirket özeti (Intelligence)',
      subtitle:
        'Bu ayki KPI’lar, takip yükü ve kaynak performansı.',
      refresh: 'Yenile',
      loadFailed: 'Özet yüklenemedi',
      period: 'Dönem',
      newLeads: 'Yeni kayıt',
      newCustomers: 'Yeni müşteri',
      conversion: 'Satış dönüşüm',
      awaitingReply: 'Cevap bekleyen',
      todayTasks: 'Bugünkü görev',
      totalLeads: 'Toplam lead',
      lostStalled: 'Olumsuz / takılmış',
      bestSource:
        'En verimli kaynak (≥3 lead): {label} — %{rate} müşteri ({n} lead örneği)',
      updatedAt: 'Güncelleme',
    },
    chat: {
      title: 'Satış Asistanı',
      subtitle:
        'CRM verileriniz hakkında soru sorun.',
      pageTitle: 'Satış Asistanı',
      pageSubtitle:
        'CRM verileriniz hakkında soru sorun.',
      open: 'Asistanı aç',
      close: 'Kapat',
      placeholder: 'Sorunuzu yazın… (Enter gönderir)',
      composerPlaceholder: 'Satış asistanına bir soru sorun...',
      composerLabel: 'Asistan mesajı',
      send: 'Gönder',
      sendFailed: 'Yanıt alınamadı. Bağlantınızı kontrol edip tekrar deneyin.',
      thinking: 'Yanıt hazırlanıyor…',
      emptyHint: 'Örn: “Bugün ne yapmalıyım?” veya “Bekleyen teklifler neler?”',
      disclaimer: 'AI yanıtı bilgilendirme amaçlıdır; kritik kararlar için CRM kayıtlarını doğrulayın.',
      newChat: 'Yeni Sohbet',
      loadFailed: 'Sohbet geçmişi yüklenemedi',
      loadingHistory: 'Geçmiş yükleniyor…',
      untitled: 'Yeni sohbet',
      toolWorking: 'CRM inceleniyor…',
      searchChats: 'Sohbet ara',
      pastChats: 'Geçmiş sohbetler',
      groupToday: 'Bugün',
      groupYesterday: 'Dün',
      groupLast7: 'Son 7 gün',
      groupOlder: 'Daha eski',
      listFailed: 'Konuşmalar yüklenemedi. Lütfen tekrar deneyin.',
      historyFailed: 'Bu sohbet yüklenemedi. Lütfen tekrar deneyin.',
      archiveChat: 'Sohbeti arşivle',
      archiveFailed: 'Sohbet arşivlenemedi. Lütfen tekrar deneyin.',
      retry: 'Tekrar dene',
      noConversations: 'Henüz sohbet yok.',
      openSidebar: 'Sohbet listesini aç',
      closeSidebar: 'Sohbet listesini kapat',
      unavailableTitle: 'Asistan şu an kullanılamıyor',
      unavailableBody: 'AI sohbet bu hesap için aktif değil veya yapılandırılmamış.',
      suggestionOffer: "Roof Tattoo'nun teklifini hatırlıyor musun?",
      suggestionFollowups: 'Bugün takip etmem gereken leadler hangileri?',
      suggestionSales: 'Bu ay satışlar nasıl?',
      suggestionRisk: 'En riskli leadler hangileri?',
      suggestionToday: 'Bugün ne yapmalıyım?',
      suggestionCritical: 'En kritik leadler hangileri?',
      suggestionPendingOffers: 'Bekleyen teklifler neler?',
      emptySuggestion1: 'Bugün ne yapmalıyım?',
      emptySuggestion2: 'En kritik leadler hangileri?',
      emptySuggestion3: 'Bekleyen teklifler neler?',
      emptySuggestion4: "Roof Tattoo'nun teklifini hatırlıyor musun?",
      welcomeTitle: 'Bugün nasıl yardımcı olabilirim?',
      welcomeBody:
        "CRM'inizdeki müşteriler, teklifler, aktiviteler ve satış fırsatları hakkında soru sorabilirsiniz.",
      toolChecking: 'Bilgiler kontrol ediliyor…',
      toolPreparing: 'Yanıt hazırlanıyor…',
      streamInterrupted: 'Yanıt yarım kaldı. Lütfen tekrar deneyin.',
      createFailed: 'Yeni sohbet oluşturulamadı. Lütfen tekrar deneyin.',
      feedbackCorrect: 'Doğru',
      feedbackWrong: 'Yanlış',
      feedbackThanks: 'Doğru olarak işaretlendi',
      feedbackWrongSaved: 'Yanlış olarak işaretlendi. Asistan bu düzeltmeyi benzer sorularda dikkate alacak.',
      feedbackPlaceholder: 'Doğrusu ne olmalıydı? (ör. "Roof Tattoo\'dan ₺12.000 geldi, toplamı değil o işletmeyi sordum")',
      feedbackSave: 'Düzeltmeyi kaydet',
      feedbackCancel: 'Vazgeç',
      feedbackEdit: 'Düzeltmeyi değiştir',
      feedbackUndo: 'İşareti kaldır',
      feedbackFailed: 'Geri bildirim kaydedilemedi. Lütfen tekrar deneyin.',
      relativeJustNow: 'Az önce',
      relativeMinutes: '{n} dk',
      relativeHours: '{n} sa',
      relativeDays: '{n} g',
    },
    leadImport: {
      title: 'Excel ile Toplu Ekle',
      subtitle: 'Şablonu indirin, doldurun ve seçtiğiniz kategoriye aktarın.',
      category: 'Kategori',
      downloadTemplate: 'Excel Şablonunu İndir',
      selectFile: 'Excel Dosyası Seç',
      import: 'İçe Aktar',
      importing: 'Aktarılıyor...',
      close: 'Kapat',
      success: '{count} müşteri başarıyla eklendi.',
      partial: '{created} eklendi, {failed} satırda hata oluştu.',
      failed: 'Hiçbir kayıt eklenemedi. Hataları kontrol edin.',
      errorsTitle: 'Hatalı satırlar',
      row: 'Satır',
      fileHint: 'Yalnızca .xlsx · en fazla 500 satır',
      historyTitle: 'İçe aktarma geçmişi',
      historyEmpty: 'Henüz kayıtlı içe aktarma yok.',
      historyFile: 'Dosya',
      historyCreated: '{count} eklendi',
      historyFailed: '{count} hatalı satır',
      historyRemaining: '{count} müşteri kaldı',
      deleteBatch: 'Toplu sil',
      deleteBatchConfirm:
        'Bu içe aktarmadan eklenen {count} müşteri kalıcı olarak silinecek. Devam edilsin mi?',
      deleteBatchSuccess: '{count} müşteri silindi.',
    },
    leadDiscovery: {
      title: 'Yeni işletme bul',
      subtitle: 'Bölgedeki işletmeleri tarayıp CRM’e aktarın.',
      city: 'Şehir',
      cityHint: 'Tüm Türkiye — il veya ilçe adı Google ile konumlandırılır (ör. Sakarya, Adapazarı, Denizli)',
      district: 'İlçe',
      districtOptional: 'Opsiyonel',
      sectorKeyword: 'Sektör anahtar kelimesi',
      sectorPlaceholder: 'örn. berber, kuaför, dövme stüdyosu',
      category: 'CRM kategorisi',
      radius: 'Tarama yarıçapı (metre)',
      scan: 'Tara',
      scanning: 'Taranıyor...',
      close: 'Kapat',
      usageRemaining: '{remaining}/{quota} sorgu kaldı',
      usageWarning: 'Kota uyarısı',
      usageLoadFailed: 'Kota bilgisi yüklenemedi',
      requiredFields: 'Şehir ve sektör zorunludur',
      categoryRequired: 'Kategori seçin',
      scanFailed: 'Tarama başarısız',
      quotaTitle: 'Kota Onayı',
      quotaConfirm: 'Devam Et',
      resultsTitle: '{count} işletme bulundu',
      alreadyAdded: 'Zaten ekli',
      lowDigital: 'Düşük dijital varlık',
      noAddress: 'Adres yok',
      noPhone: 'Telefon yok',
      rating: 'Puan',
      selectAll: 'Tümünü seç',
      deselectAll: 'Seçimi kaldır',
      noSelection: 'Aktarılacak kayıt seçin',
      importSelected: 'Seçilenleri Aktar ({count})',
      importing: 'Aktarılıyor...',
      importSuccess: '{created} eklendi, {updated} güncellendi',
      subtitleEmployee: 'Google Places ile bölgedeki işletmeleri tarayın; seçtiklerinizi yönetici onayına talep olarak gönderin.',
      alreadyRequested: 'Talep bekliyor',
      requestSelected: 'Talep Gönder ({count})',
      requesting: 'Gönderiliyor...',
      requestSuccess: '{created} talep yönetici onayına gönderildi, {skipped} atlandı',
      importFailed: 'Aktarma başarısız',
      discoverLeads: 'Yeni işletme bul',
    },
    stats: {
      total: 'Toplam',
      active: 'Aktif',
      demo: 'Demo',
      customer: 'Müşteri',
    },
    salesFunnel: {
      title: 'Satış Hunisi',
      conversion: 'dönüşüm',
    },
    statuses: {
      Yeni: 'Yeni',
      'İletişime Geçildi': 'İletişime Geçildi',
      'Takip Bekliyor': 'Takip Bekliyor',
      'Demo Gönderildi': 'Demo Gönderildi',
      'Görüşme Planlandı': 'Görüşme Planlandı',
      'Teklif Verildi': 'Teklif Verildi',
      Müşteri: 'Müşteri',
      Olumsuz: 'Olumsuz',
      'Cevap Yok': 'Cevap Yok',
    },
    priorities: {
      yuksek: 'Yüksek',
      orta: 'Orta',
      dusuk: 'Düşük',
    },
    requestsPage: {
      pending: 'Bekleyen',
      approved: 'Onaylanan',
      rejected: 'Reddedilen',
      all: 'Tümü',
      statusPending: 'Bekliyor',
      statusApproved: 'Onaylandı',
      statusRejected: 'Reddedildi',
      loading: 'Talepler yükleniyor...',
      emptyOwner: 'Bu filtrede talep yok.',
      emptyEmployee: 'Henüz talep göndermediniz.',
      business: 'İşletme',
      category: 'Kategori',
      priority: 'Öncelik',
      status: 'Durum',
      submittedAt: 'Gönderim',
      actions: 'İşlem',
      review: 'İncele',
    },
    analyticsPage: {
      loading: 'Analiz yükleniyor...',
      noFunnelData: 'Henüz yeterli veri yok. Müşteri ekledikçe satış hunisi oluşacak.',
      stageSuccessRates: 'Aşama Başarı Oranları',
      records: 'kayıt',
      fromPreviousStage: 'Önceki aşamadan',
      toNextStage: 'Sonraki aşamaya',
      withinTotal: 'Toplam içinde',
      topCity: 'En başarılı şehir',
      sales: 'satış',
      noCityData: 'Şehir verisi bulunamadı. Müşteri kayıtlarına şehir ekleyin.',
      topCategory: 'En başarılı kategori',
      noCategoryData: 'Kategori verisi bulunamadı.',
      topHour: 'En verimli saat',
      messages: 'mesaj',
      noHourData: 'Saat verisi bulunamadı.',
      topDay: 'En verimli gün',
      noDayData: 'Gün verisi bulunamadı.',
      responseRate: 'cevap oranı',
      dailyContactTitle: 'Günlük iletişim',
      dailyContactTotal: 'Toplam iletişim',
      dailyContactHint: 'İlk mesaj tarihi veya mesaj / telefon / demo aktivitesi olan kayıtlar sayılır.',
      dailyContactEmpty: 'Bu tarihte iletişim kaydı yok.',
      dailyContactPeople: 'kişi',
      pickDate: 'Tarih',
    },
    revenue: {
      loading: 'Gelir verileri yükleniyor...',
      notFound: 'Gelir verisi bulunamadı.',
      loadFailed: 'Gelir verileri yüklenemedi.',
      retry: 'Tekrar dene',
      totalRevenue: 'Alınan tutar',
      thisMonth: 'Bu ay',
      thisYear: 'Bu yıl',
      allTime: 'Tüm zamanlar',
      avgSale: 'Ortalama ödeme',
      salesCount: 'Ödeme kaydı',
      monthlyRevenue: 'Aylık gelir',
      dailyRevenue: 'Günlük gelir',
      noSalesYet: 'Bu dönemde kayıtlı ödeme yok.',
      categoryRevenue: 'Kategori dağılımı',
      noCategorySales: 'Bu dönemde kategori geliri yok.',
      sales: 'ödeme',
      recentSales: 'Ödemeler',
      noRecentSales: 'Bu dönemde ödeme kaydı yok.',
      business: 'İşletme',
      category: 'Kategori',
      city: 'Şehir',
      amount: 'Tutar',
      date: 'Tarih',
      offer: 'Teklif',
      received: 'Alınan',
      remaining: 'Kalan',
      year: 'Yıl',
      month: 'Ay',
      allMonths: 'Tüm yıl',
      previous: 'Önceki dönem',
      next: 'Sonraki dönem',
      vsPrevious: 'önceki döneme göre',
      emptyHint: 'Müşteri kartından “Alınan miktar” eklediğiniz tutarlar burada görünür.',
      payments: 'ödeme',
      offered: 'Teklif toplamı',
    },
  },
  en: {
    sidebar: {
      dashboard: 'Today',
      tasks: 'Tasks',
      revenue: 'Revenue',
      requests: 'Requests',
      myRequests: 'My Requests',
      reports: 'Reports',
      leadDiscovery: 'Find new businesses',
      analytics: 'Numbers',
      intelligence: 'Assistant',
      categories: 'Customers',
      noCategoriesOwner: 'Use the button below to add categories.',
      noCategoriesEmployee: 'No categories yet.',
      organization: 'Settings',
      settings: 'Settings',
      manageCategories: 'Categories',
      manageTags: 'Tags',
      manageProducts: 'Products & prices',
      manageEmployees: 'Team',
      accountSettings: 'My account',
      expandSection: 'Expand section',
      collapseSection: 'Collapse section',
      newList: 'New list',
      collapseMenu: 'Collapse menu',
      expandMenu: 'Expand menu',
      analyticsItems: {
        'satis-hunisi': 'Funnel',
        'analiz-donusum': 'Conversion',
        'analiz-sehir': 'Cities',
        'analiz-kategori': 'Industries',
        'analiz-saat': 'Hours',
        'analiz-gun': 'Days',
        'analiz-gunluk-iletisim': 'Daily contact',
        'analiz-mesaj-surumleri': 'Message variants',
      },
      intelligenceItems: {
        'intel-overview': 'Company overview',
        'intel-diagnoses': 'What is stuck',
        'intel-actions': 'Suggested work',
        'intel-assistant': 'Chat',
        'intel-ai-usage': 'AI connection',
        'intel-agent': 'Agent',
        'intel-agents': 'Agents',
      },
    },
    header: {
      logout: 'Sign Out',
      employee: 'Staff',
      individual: 'Individual',
      accountSettings: 'Account Settings',
      openMenu: 'Open menu',
      closeMenu: 'Close menu',
    },
    accountSettings: {
      title: 'Account Settings',
      subtitle: 'Manage your profile and password',
      profileSection: 'Profile',
      passwordSection: 'Change Password',
      username: 'Username',
      email: 'Email',
      companyName: 'Company Name',
      accountType: 'Account Type',
      role: 'Role',
      emailStatus: 'Email Status',
      verified: 'Verified',
      unverified: 'Not verified',
      resendVerification: 'Resend verification email',
      resending: 'Sending...',
      verificationSent: 'Verification email sent.',
      currentPassword: 'Current Password',
      newPassword: 'New Password',
      confirmPassword: 'Confirm New Password',
      save: 'Save',
      saving: 'Saving...',
      saved: 'Settings saved.',
      owner: 'Account Owner',
      employee: 'Staff',
      company: 'Company',
      individual: 'Individual',
      passwordHint: 'Leave password fields empty if you do not want to change it.',
      emailChangeNote: 'If you change your email, a verification link will be sent to the new address.',
      deleteSection: 'Delete Account',
      deleteWarningOwner:
        'Deleting your account permanently removes all customer records, categories, tags, staff accounts, and other organization data. This cannot be undone.',
      deleteWarningEmployee:
        'Deleting your account permanently removes your profile and related data. This cannot be undone.',
      deletePassword: 'Your password',
      confirmUsername: 'Type your username',
      confirmUsernameHint: 'Enter your username exactly to confirm.',
      deleteAccount: 'Delete My Account',
      deleting: 'Deleting...',
      deleteConfirmOwner:
        'Are you sure you want to permanently delete your account and all organization data?',
      deleteConfirmEmployee: 'Are you sure you want to permanently delete your account?',
    },
    views: {
      dashboard: {
        title: 'Today',
        description: 'What to do next and this week in numbers',
      },
      tasks: {
        title: 'Tasks',
        description: 'Your own to-dos, repeating work and customer-linked tasks',
      },
      revenue: {
        title: 'Numbers',
        description: 'Received payments by month and year, offer comparison and category split',
      },
      reports: {
        title: 'Numbers',
        description: 'Weekly and monthly summary; download as CSV, Excel or PDF',
      },
      requests: {
        title: 'Requests',
        description: 'Approve or reject staff lead requests',
      },
      myRequests: {
        title: 'My Requests',
        description: 'Status of lead requests you submitted',
      },
      selectCategory: 'Select a category',
      customers: 'Customers',
      categoryTracking: 'Customer tracking and market research',
      categoryReadOnly: 'View customer status and submit requests',
      analytics: {
        'satis-hunisi': {
          title: 'Numbers',
          description: 'Conversion rates across your sales process',
        },
        'analiz-donusum': {
          title: 'Numbers',
          description: 'Success percentage at each sales stage',
        },
        'analiz-sehir': {
          title: 'Numbers',
          description: 'Top-performing cities',
        },
        'analiz-kategori': {
          title: 'Numbers',
          description: 'Performance by industry category',
        },
        'analiz-saat': {
          title: 'Numbers',
          description: 'Most effective outreach hours',
        },
        'analiz-gun': {
          title: 'Numbers',
          description: 'Best days of the week for outreach',
        },
        'analiz-gunluk-iletisim': {
          title: 'Numbers',
          description: 'Contacts by category for the selected day',
        },
        'analiz-mesaj-surumleri': {
          title: 'Numbers',
          description: 'How far each message variant got leads, and why leads said no',
        },
      },
      intelligence: {
        'intel-overview': {
          title: 'Assistant',
          description: 'How the company is doing and who to call first today',
        },
        'intel-diagnoses': {
          title: 'Assistant',
          description: 'Where sales get stuck and what could help',
        },
        'intel-actions': {
          title: 'Assistant',
          description: 'Work the assistant suggests; applied once you approve',
        },
        'intel-assistant': {
          title: 'Assistant',
          description: 'Ask about your customers and sales',
        },
        'intel-ai-usage': {
          title: 'AI connection',
          description: 'Connection status, test and usage history',
        },
        'intel-agent': {
          title: 'Assistant',
          description: 'Checks the website, Instagram and booking system of businesses not yet contacted',
        },
        'intel-agents': {
          title: 'Assistant',
          description: 'What the agents found: check the source, approve, edit or reject',
        },
      },
    },
    reports: {
      weekly: 'Weekly Report',
      monthly: 'Monthly Report',
      weeklyDesc: 'Summarizes weekly sales performance, new leads, and conversion rates.',
      monthlyDesc: 'Shows monthly customer acquisition, conversion rates, and category performance.',
      loading: 'Loading report...',
      loadFailed: 'Could not load report data.',
      retry: 'Try again',
      exportFailed: 'Export failed',
      downloading: 'Downloading...',
      creating: 'Generating...',
      csv: 'CSV',
      excel: 'Excel',
      pdf: 'PDF Report',
      newLeads: 'New Leads',
      newCustomers: 'New Customers',
      conversionRate: 'Conversion Rate',
      funnelEndRate: 'Funnel close rate',
      periodRevenue: 'Period Revenue',
      salesCount: 'sales',
      avgSale: 'Avg.',
      previousPeriod: 'Previous period',
      prevPeriod: 'Previous period',
      nextPeriod: 'Next period',
      currentPeriod: 'Current period',
      statusBreakdown: 'Status Breakdown',
      noLeadsThisPeriod: 'No new leads in this period.',
      categorySummary: 'Category Summary',
      noCategoryData: 'No category data.',
      category: 'Category',
      customer: 'Customer',
      periodSales: 'Period Sales',
      business: 'Business',
      city: 'City',
      amount: 'Amount',
      date: 'Date',
    },
    session: {
      idleLogout: 'Your session was closed after {minutes} minutes of inactivity.',
    },
    confirm: {
      title: 'Are you sure?',
      cancel: 'Cancel',
      delete: 'Delete',
      deleteLead: 'Delete "{name}"? This action cannot be undone.',
      deleteEmployee: 'Delete staff member "{name}"?',
      deleteCategory: 'Delete category "{name}"? All customer records in this category will be removed.',
      deleteTag: 'Delete tag "{name}"?',
      deleteAccount: 'Delete Account',
      deleteImportBatch: 'Delete Import',
    },
    common: {
      loading: 'Loading...',
      edit: 'Edit',
      add: 'Add',
      addTask: 'Add Task',
      days: 'days',
      daysNoResponse: 'days no reply',
      last: 'Last',
      noRecords: 'No records yet.',
      newLead: 'New',
      createRequest: 'Create Request',
      search: 'Search...',
      allStatuses: 'All Statuses',
      allTags: 'All Tags',
      allPriorities: 'All Priorities',
      allCities: 'All Cities',
      actions: 'Actions',
      contact: 'Contact',
      process: 'Process',
      business: 'Business',
      tag: 'Tag',
      priority: 'Priority',
      status: 'Status',
      page: 'Page {page} / {total}',
      previousPage: 'Previous',
      nextPage: 'Next',
      importExcel: 'Excel',
      filters: 'Filters',
      selectAll: 'Select all records on this page',
      selectLead: 'Select record',
      bulkSelected: '{count} selected',
      bulkPriority: 'Change priority',
      bulkStatus: 'Change status',
      bulkAddTag: 'Add tag',
      bulkRemoveTag: 'Remove tag',
      bulkApply: 'Apply',
      bulkClear: 'Clear selection',
      bulkFailed: 'Bulk update failed.',
    },
    tasks: {
      myTasks: 'My to-dos',
      allTasks: 'All tasks',
      addPlaceholder: 'Type a new task, press Enter',
      add: 'Add',
      dueToday: 'Today',
      dueTomorrow: 'Tomorrow',
      noDate: 'No date',
      pickDate: 'Pick a date',
      overdue: 'Overdue',
      today: 'Today',
      tomorrow: 'Tomorrow',
      thisWeek: 'Next 7 days',
      later: 'Later',
      noDateGroup: 'No date',
      open: 'Open',
      done: 'Done',
      empty: 'No open tasks. Type above and press Enter to add one.',
      emptyToday: 'Nothing due today.',
      emptyDone: 'No completed tasks yet.',
      emptyLead: 'No tasks for this customer.',
      lateDays: '{days} days late',
      title: 'Title',
      notes: 'Notes',
      notesPlaceholder: 'Add details (optional)',
      date: 'Date',
      time: 'Time',
      priority: 'Priority',
      priorities: { dusuk: 'Low', orta: 'Medium', yuksek: 'High' },
      repeat: 'Repeat',
      recurrences: { none: 'Does not repeat', daily: 'Every day', weekdays: 'Every weekday', weekly: 'Every week', monthly: 'Every month' },
      lead: 'Customer',
      save: 'Save',
      cancel: 'Cancel',
      remove: 'Remove',
      removeConfirm: 'Remove this task?',
      markDone: 'Mark as done',
      markOpen: 'Reopen',
      nextCreated: 'Next repeat: {date}',
      failed: 'Something went wrong, try again.',
      leadFollowups: 'Customer follow-ups',
      seeAll: 'All tasks',
      summaryTitle: 'Overview',
      recurringTitle: 'Repeating work',
      recurringEmpty: 'No repeating tasks. Open a task and pick “Repeat”.',
      linkedTitle: 'Linked to customers',
      highPriority: 'High priority',
      openTotal: 'Open tasks',
      listView: 'List',
      newBoard: 'New board',
      boardNamePlaceholder: 'Board name (e.g. Sales pipeline, Client X setup)',
      personalBoard: 'Personal',
      teamBoard: 'Team',
      personalHint: 'Only you can see it',
      teamHint: 'Everyone on the team sees it and adds cards',
      createBoard: 'Create board',
      addCard: 'Add card',
      addCardPlaceholder: 'Card title, Enter',
      addColumn: 'Add column',
      columnNamePlaceholder: 'Column name',
      rename: 'Rename',
      deleteColumn: 'Delete column',
      deleteColumnBlocked: 'This column has cards; move them first.',
      archiveBoard: 'Archive board',
      archiveBoardConfirm: 'Archive this board? Cards are kept and stay in the List view.',
      assignee: 'Assignee',
      column: 'Column',
      noCards: 'No cards',
      moveFailed: 'Could not move the card, try again.',
    },
    dashboard: {
      loading: 'Loading...',
      loadFailed: "Could not load today's data.",
      retry: 'Retry',
      title: 'Today',
      subtitle: 'What to do next and this week in numbers',
      totalLeads: 'Total businesses',
      activeFollowUp: 'In follow-up',
      todayTasks: "Today's work",
      awaitingReply: 'Awaiting reply',
      addedThisWeek: 'Added this week',
      greetingMorning: 'Good morning',
      greetingDay: 'Hello',
      greetingEvening: 'Good evening',
      sentenceTasks: 'You have {count} things to do today.',
      sentenceNoTasks: 'Nothing is planned for today.',
      sentenceUrgent: 'Most urgent: {name}, silent for {days} days.',
      sentenceAwaiting: '{count} businesses have not replied for more than {days} days.',
      nextUpTitle: 'Next up',
      nextUpEmpty: 'Nothing queued. Add a task or pick a business from a list.',
      nextUpMore: '{count} more',
      nextUpLess: 'Show less',
      silentFor: 'silent for {days} days',
      dueToday: 'today',
      thisWeekTitle: 'This week',
      detailsTitle: 'Details',
      openLead: 'Open',
      noReplyAlert: '{count} customers with no reply for {days} days',
      noReplyHint: 'Remember to send follow-up messages or update their status.',
      empty: 'No records yet. Create a category and add customers to get started.',
      emptyNoLeads: 'No customer records yet. Add a task or add customers from your categories.',
      addCategory: 'Add Category',
      awaitingCustomers: 'Customers Awaiting Reply',
      todayTasksTitle: "Today's Tasks",
      noTasksToday: 'No tasks scheduled for today',
      upcomingFollowUps: 'Upcoming Follow-ups',
      noUpcomingFollowUps: 'No upcoming follow-ups',
      recentMeetings: 'Recent Meetings',
      noRecentMeetings: 'No meeting records yet',
      recentCustomers: 'Recent Customers',
      noRecentCustomers: 'No customer records yet',
      automationTitle: 'Reminders',
      noAutomationNotifications: 'No automation alerts right now',
      dailySummaryTitle: "Today's Summary",
      dailyNewLeads: 'New leads',
      dailyNewCustomers: 'New customers',
      dailySales: 'Sales',
      dailyRevenue: 'Revenue',
      dailyContacts: 'Contacts',
      dailyContactsByCategory: 'Today’s contacts by category',
      dailyContactsEmpty: 'No contacts logged today. Add first message date or an activity.',
      contactCount: 'people',
      dailyDemoSent: 'Demos sent',
      dailyOffers: 'Offers made',
      dailyNegative: 'Marked negative',
      totalsTitle: 'Totals (currently in status)',
      totalsHint: 'Today’s actions above, total leads currently in each status below.',
    },
    communication: {
      title: 'Communication Hub',
      whatsapp: 'WhatsApp',
      call: 'Call',
      instagram: 'Instagram',
      email: 'Email',
      readyMessages: 'Quick Messages',
      copy: 'Copy',
      copied: 'Copied',
      openWhatsApp: 'WhatsApp',
      unavailable: 'No contact info for this channel',
      templateIntro: 'Introduction',
      templateFollowUp: 'Follow-up',
      templateDemo: 'Demo notice',
      templateMeeting: 'Meeting request',
      templateIntroBody:
        'Hi {yetkili}, I am from BehTech. I would like to share how we can help {isletme_adi}. Could you let me know a good time to connect?',
      templateFollowUpBody:
        'Hi {yetkili}, following up on our previous message about {isletme_adi}. Could you share a convenient time for a quick reply?',
      templateDemoBody:
        'Hi {yetkili}, sharing the demo/link we prepared for {isletme_adi}. We would love your feedback after you review it.',
      templateMeetingBody:
        'Hi {yetkili}, can we schedule a short online meeting for {isletme_adi}? Please share your preferred day and time.',
      emailSubject: '{isletme_adi} — BehTech Sales Hub',
      customTitle: 'Write your own message',
      customHint: 'Edit the message; variables are filled in for this contact automatically. Your text is kept for the next lead too.',
      customPlaceholder: 'Hi {hitap}, regarding {isletme_adi}…',
      customVariables: 'Insert variable',
      customPreview: 'Preview for this contact',
      customClear: 'Clear',
      customEmpty: 'Type a message to see the preview',
      savedTemplates: 'My saved templates',
      saveTemplate: 'Save as template',
      updateTemplate: 'Update template',
      templateNamePlaceholder: 'Template name (e.g. Price offer)',
      templateSaved: 'Template saved',
      templateDeleted: 'Template deleted',
      templateSaveFailed: 'Could not save template',
      templateDeleteConfirm: 'Delete this template?',
      templateNone: 'No saved templates yet',
      templateEditing: 'Editing',
      templateNewDraft: 'New template',
    },
    ai: {
      suggestButton: 'AI suggest',
      suggestLoading: 'Suggesting…',
      suggestHint: 'Draft message from lead context (AI)',
      suggestFailed: 'Could not get suggestion',
      aiDraftLabel: 'AI draft',
      templateDraftLabel: 'Template',
      summarizeTitle: 'AI lead summary',
      summarizeButton: 'Generate summary',
      summarizeLoading: 'Summarizing…',
      summarizeShow: 'Show',
      summarizeHide: 'Hide',
      summarizeFailed: 'Could not load summary',
      prioritiesTitle: 'Call first today (AI)',
      prioritiesHint:
        'Not the same as “AI lead summary” on lead detail. List stays stable today; use refresh to recalculate.',
      prioritiesLoading: 'Loading list…',
      prioritiesRefresh: 'Refresh list',
      prioritiesFailed: 'Could not load priorities',
      prioritiesEmpty: 'No priority leads right now.',
      prioritiesOpenLead: 'Open lead detail',
      scoreLabel: 'Score',
      batchScoreTitle: 'Batch score refresh',
      batchScoreHint:
        'Recomputes every lead’s follow-up score. Refreshed automatically each night at 02:00.',
      batchScoreButton: 'Update scores',
      batchScoreRunning: 'Updating…',
      batchScoreDone: 'Done: {count} leads scored.',
      batchScoreFailed: 'Batch update failed',
      agentTitle: 'Sales assistant (limited)',
      agentPlaceholder: 'e.g. Which leads should I prioritize this week?',
      agentAsk: 'Ask',
      agentRunning: 'Generating answer…',
      agentFailed: 'Assistant could not respond',
      proposalsTitle: 'Pending AI actions',
      proposalsHint:
        'Approve: schedules the follow-up and logs it. Reject: removes the suggestion.',
      proposalsEmpty: 'No pending approvals.',
      proposalsApprove: 'Approve',
      proposalsReject: 'Reject',
      proposalsQueue: 'Send for approval',
      proposalsQueued: 'Added to approval queue',
      proposalsActionAccept: 'Apply priority plan',
      de4ActionsTitle: 'AI action proposals (DE-4)',
      de4ActionsHint: 'After approval, only selected actions write to CRM (v1: activity log).',
      de4ActionsEmpty: 'No DE-4 actions to show.',
      de4ActionsStatusProposed: 'Proposed',
      de4ActionsSourceDiagnosis: 'Source diagnosis',
      de4ActionsSuggestedAt: 'Suggested at',
      de4ActionsExecuteSoon: 'This type cannot be executed yet',
      de4ActionsApprove: 'Approve',
      de4ActionsEdit: 'Edit',
      de4ActionsCancelAction: 'Cancel',
      de4ActionsExecute: 'Execute',
      de4ActionsExecuting: 'Executing…',
      de4ActionsExecuted: 'Executed',
      de4ActionsFailed: 'Failed',
      de4ActionsCancelled: 'Cancelled',
      de4ActionsExpired: 'Expired',
      de4ActionsStatusApproved: 'Approved',
      de4ActionsConfirmExecuteTitle: 'Execute action',
      de4ActionsConfirmExecuteBody:
        'This will apply the approved change on the lead record. Are you sure you want to continue?',
      de4ActionsConfirmCancelTitle: 'Cancel action',
      de4ActionsConfirmCancelBody: 'Are you sure you want to cancel this action?',
      de4ActionsConfirmCancel: 'Dismiss',
      de4ActionsConfirmOk: 'Yes, execute',
      de4ActionsConfirmCancelOk: 'Yes, cancel it',
      de4ActionsEditTitle: 'Edit action',
      de4ActionsSave: 'Save',
      de4ActionsFieldNote: 'Note',
      de4ActionsFieldPriority: 'Priority',
      de4ActionsFieldStatus: 'Status',
      de4ActionsFieldNoteText: 'Note text',
      de4ActionsFieldSeparator: 'Separator',
      de4ActionsFieldActivityType: 'Activity type',
      de4ActionsFieldTitle: 'Title',
      de4ActionsFieldDescription: 'Description',
      de4ActionsGroupCount: '{count} proposals',
      de4ActionsGroupExpand: 'Review',
      de4ActionsGroupCollapse: 'Hide',
      de4ActionsActiveTitle: 'Active actions',
      de4ActionsPastTitle: 'Past activities',
      de4ActionsPastHint: 'Executed, cancelled, or failed actions.',
      de4ActionsPastEmpty: 'No past actions yet.',
      de4ActionsErrorGeneric: 'Could not complete the action. Please try again.',
      runHistoryTitle: 'Recent AI runs',
      runHistoryEmpty: 'No runs yet.',
      runHistoryShow: 'Show list',
      runHistoryHide: 'Hide list',
      runTypeBatch: 'Batch score',
      runTypeAgent: 'Assistant',
      runStatusDone: 'Done',
      runStatusFailed: 'Failed',
      diagnosisInterpretButton: 'AI insight',
      diagnosisInterpretLoading: 'Preparing AI insight…',
      diagnosisInterpretUnavailable: 'AI insight is not available right now.',
      diagnosisInterpretNotFound: 'This diagnosis is no longer available.',
      diagnosisInterpretQuota: 'AI usage quota exceeded.',
      diagnosisInterpretInvalidOutput:
        'Could not generate AI insight. Diagnosis data is still available.',
      diagnosisInterpretGenericError: 'Something went wrong while generating AI insight.',
      diagnosisInterpretCachedBadge: 'From cache',
      diagnosisInterpretSummary: 'Summary',
      diagnosisInterpretWhy: 'Why it matters',
      diagnosisInterpretFindings: 'Key findings',
      diagnosisInterpretActions: 'Recommended actions',
      diagnosisInterpretBridgeTitle: 'Suggested action (DE-4)',
      diagnosisInterpretBridgeHint:
        'After approval, use Execute to write to CRM. AI does not mutate CRM automatically.',
      diagnosisInterpretBridgeLoading: 'Loading actions…',
      diagnosisInterpretBridgeReason: 'Reason',
      de4ActionTypeLogActivity: 'Create follow-up activity',
      de4ActionTypeNoteAppend: 'Append lead note',
      de4ActionTypeFollowUp: 'Follow-up task',
      de4ActionTypeStatusChange: 'Status change',
      de4ActionTypePriorityChange: 'Priority change',
      diagnosisInterpretConfidence: 'Confidence',
      diagnosisInterpretHide: 'Hide insight',
      diagnosisInterpretDisabledTitle: 'AI insight is not available right now',
      diagnosisInterpretStatusLoading: 'Checking AI availability…',
    },
    salesDiagnoses: {
      title: 'Sales diagnoses',
      subtitle:
        'Rule-based priority list.',
      loadFailed: 'Could not load diagnoses',
      empty: 'No active diagnoses — data looks normal.',
      noLeadPriorityList: 'No lead-level priority list for this diagnosis.',
      impactDistribution: 'Priority mix:',
      impactHigh: 'high',
      impactMedium: 'medium',
      impactLow: 'low',
      openLead: 'Open',
      scoreLabel: 'Score',
      daysSuffix: 'd',
      offerAgeSuffix: 'offer',
      diagnosisModifierSuffix: 'diagnosis',
      viewDetails: 'View details',
      history: 'History',
      firstSeen: 'First seen',
      lastUpdated: 'Last updated',
      affectedLeads: 'Affected leads',
      currentValue: 'Current value',
      previousValue: 'Previous value',
      change: 'Change',
      syncButton: 'Update diagnoses',
      syncing: 'Updating',
      syncSuccess: 'Diagnosis history updated.',
      syncFailed: 'Could not update diagnoses.',
      historyNotFound: 'No history found for this diagnosis.',
      historyEmpty: 'No history data for this diagnosis yet.',
      historyLoadFailed: 'Could not load history.',
      diagnosisStatus: 'Diagnosis status',
      metricSection: 'Metric',
      timeline: 'History timeline',
      vsPreviousObservation: 'vs previous observation',
      durationLabel: 'Duration',
      durationDays: '{n} days',
      resolvedAt: 'Resolved',
      noLongerActive: 'This diagnosis is no longer active.',
      loadMoreHistory: 'Load more',
      closeDetails: 'Close',
      triggerSync: 'Sync',
      triggerResolve: 'Resolve',
      stateNew: 'New',
      stateActive: 'Active',
      stateImproving: 'Improving',
      stateWorsening: 'Worsening',
      stateResolved: 'Resolved',
      metricDaysSinceLastContact: 'Days since last contact',
      metricPendingOfferAge: 'Pending offer age (days)',
      metricDemoToOffer: 'Demo → offer conversion',
      metricOfferToWon: 'Offer → won conversion',
      placeholderDash: '—',
      trendSection: 'Trend summary',
      trendDirectionNewlyDetected: 'Newly detected',
      trendDirectionWorsening: 'Worsening',
      trendDirectionImproving: 'Improving',
      trendDirectionStable: 'Stable',
      trendDirectionResolved: 'Resolved',
      trendDirectionReopened: 'Reopened',
      trendLastChange: 'Latest change',
      trendReasons: 'Why',
      trendActiveDays: 'Active duration',
      trendReopenCount: 'Reopen count',
      trendWorstPoint: 'Worst point',
      trendChangeSeverity: 'Severity: {from} → {to}',
      trendChangeMetric: '{metric}: {from} → {to}',
      trendChangeAffected: 'Affected leads: {from} → {to}',
      trendChangeHighPriority: 'High priority: {from} → {to}',
      reasonSeverityIncreased: 'Severity increased',
      reasonSeverityDecreased: 'Severity decreased',
      reasonMetricWorsened: 'Core metric worsened',
      reasonMetricImproved: 'Core metric improved',
      reasonAffectedIncreased: 'Affected lead count increased',
      reasonAffectedDecreased: 'Affected lead count decreased',
      reasonHighPriorityIncreased: 'High-priority lead count increased',
      reasonHighPriorityDecreased: 'High-priority lead count decreased',
      reasonLeadSetIncreased: 'Affected lead set grew',
      reasonLeadSetDecreased: 'Affected lead set shrank',
      trendNoChanges: 'No measurable change in the latest observation.',
      historyAiSection: 'Historical AI interpretation',
      historyAiButton: 'Interpret history with AI',
      historyAiLoading: 'Interpreting history…',
      historyAiCached: 'Previous AI interpretation',
      historyAiFailed: 'Could not create historical interpretation.',
      historyAiUnavailable: 'Historical AI interpretation is unavailable right now.',
      historyAiDisclaimer:
        'This interpretation is based on diagnosis history. It does not change diagnosis state or actions.',
      historyAiWhatChanged: 'What changed',
      historyAiWhyMatters: 'Why it matters',
      historyAiKeyPoints: 'Highlights',
    },
    companyIntel: {
      title: 'Company snapshot (Intelligence)',
      subtitle: 'Monthly KPIs, follow-up load and source performance.',
      refresh: 'Refresh',
      loadFailed: 'Could not load snapshot',
      period: 'Period',
      newLeads: 'New leads',
      newCustomers: 'New customers',
      conversion: 'Sales conversion',
      awaitingReply: 'Awaiting reply',
      todayTasks: "Today's tasks",
      totalLeads: 'Total leads',
      lostStalled: 'Lost / stalled',
      bestSource: 'Best source (≥3 leads): {label} — {rate}% won ({n} sample)',
      updatedAt: 'Updated',
    },
    chat: {
      title: 'Sales Assistant',
      subtitle: 'Ask questions about your CRM data.',
      pageTitle: 'Sales Assistant',
      pageSubtitle: 'Ask questions about your CRM data.',
      open: 'Open assistant',
      close: 'Close',
      placeholder: 'Type your question… (Enter to send)',
      composerPlaceholder: 'Ask the sales assistant a question...',
      composerLabel: 'Assistant message',
      send: 'Send',
      sendFailed: 'Could not get a reply. Check your connection and try again.',
      thinking: 'Preparing a reply…',
      emptyHint: 'e.g. “What should I do today?” or “Which offers are still pending?”',
      disclaimer: 'AI replies are informational; verify critical decisions against CRM records.',
      newChat: 'New chat',
      loadFailed: 'Could not load chat history',
      loadingHistory: 'Loading history…',
      untitled: 'New chat',
      toolWorking: 'Checking CRM…',
      searchChats: 'Search chats',
      pastChats: 'Past chats',
      groupToday: 'Today',
      groupYesterday: 'Yesterday',
      groupLast7: 'Last 7 days',
      groupOlder: 'Older',
      listFailed: 'Could not load conversations. Please try again.',
      historyFailed: 'Could not load this chat. Please try again.',
      archiveChat: 'Archive chat',
      archiveFailed: 'Could not archive chat. Please try again.',
      retry: 'Try again',
      noConversations: 'No chats yet.',
      openSidebar: 'Open chat list',
      closeSidebar: 'Close chat list',
      unavailableTitle: 'Assistant unavailable',
      unavailableBody: 'AI chat is not enabled or configured for this account.',
      suggestionOffer: 'Do you remember the Roof Tattoo offer?',
      suggestionFollowups: 'Which leads should I follow up today?',
      suggestionSales: 'How are sales this month?',
      suggestionRisk: 'Which leads are most at risk?',
      suggestionToday: 'What should I do today?',
      suggestionCritical: 'Which leads are most critical?',
      suggestionPendingOffers: 'Which offers are still pending?',
      emptySuggestion1: 'What should I do today?',
      emptySuggestion2: 'Which leads are most critical?',
      emptySuggestion3: 'Which offers are still pending?',
      emptySuggestion4: 'Do you remember the Roof Tattoo offer?',
      welcomeTitle: 'How can I help you today?',
      welcomeBody: 'Ask about customers, offers, activities, and sales opportunities in your CRM.',
      toolChecking: 'Verifying details…',
      toolPreparing: 'Preparing a reply…',
      streamInterrupted: 'The reply was interrupted. Please try again.',
      createFailed: 'Could not create a new chat. Please try again.',
      feedbackCorrect: 'Correct',
      feedbackWrong: 'Wrong',
      feedbackThanks: 'Marked as correct',
      feedbackWrongSaved: 'Marked as wrong. The assistant will take this correction into account on similar questions.',
      feedbackPlaceholder: 'What should the answer have been?',
      feedbackSave: 'Save correction',
      feedbackCancel: 'Cancel',
      feedbackEdit: 'Edit correction',
      feedbackUndo: 'Remove rating',
      feedbackFailed: 'Could not save your feedback. Please try again.',
      relativeJustNow: 'Just now',
      relativeMinutes: '{n}m',
      relativeHours: '{n}h',
      relativeDays: '{n}d',
    },
    leadImport: {
      title: 'Bulk Import from Excel',
      subtitle: 'Download the template, fill it in, and import into the selected category.',
      category: 'Category',
      downloadTemplate: 'Download Excel Template',
      selectFile: 'Choose Excel File',
      import: 'Import',
      importing: 'Importing...',
      close: 'Close',
      success: '{count} customers added successfully.',
      partial: '{created} added, {failed} rows had errors.',
      failed: 'No records were imported. Check the errors below.',
      errorsTitle: 'Failed rows',
      row: 'Row',
      fileHint: '.xlsx only · up to 500 rows',
      historyTitle: 'Import history',
      historyEmpty: 'No import batches yet.',
      historyFile: 'File',
      historyCreated: '{count} added',
      historyFailed: '{count} failed rows',
      historyRemaining: '{count} customers remaining',
      deleteBatch: 'Delete batch',
      deleteBatchConfirm:
        'This will permanently delete {count} customers from this import. Continue?',
      deleteBatchSuccess: '{count} customers deleted.',
    },
    leadDiscovery: {
      title: 'Lead Discovery',
      subtitle: 'Scan businesses in a region and import them to the CRM.',
      city: 'City',
      cityHint: 'All of Turkey — city or district is resolved via Google (e.g. Sakarya, Denizli)',
      district: 'District',
      districtOptional: 'Optional',
      sectorKeyword: 'Sector keyword',
      sectorPlaceholder: 'e.g. barber, hair salon, tattoo studio',
      category: 'CRM category',
      radius: 'Scan radius (meters)',
      scan: 'Scan',
      scanning: 'Scanning...',
      close: 'Close',
      usageRemaining: '{remaining}/{quota} queries left',
      usageWarning: 'Quota warning',
      usageLoadFailed: 'Could not load quota info',
      requiredFields: 'City and sector are required',
      categoryRequired: 'Select a category',
      scanFailed: 'Scan failed',
      quotaTitle: 'Quota Confirmation',
      quotaConfirm: 'Continue',
      resultsTitle: '{count} businesses found',
      alreadyAdded: 'Already added',
      lowDigital: 'Low digital presence',
      noAddress: 'No address',
      noPhone: 'No phone',
      rating: 'Rating',
      selectAll: 'Select all',
      deselectAll: 'Clear selection',
      noSelection: 'Select records to import',
      importSelected: 'Import Selected ({count})',
      importing: 'Importing...',
      importSuccess: '{created} added, {updated} updated',
      subtitleEmployee: 'Scan real businesses in an area with Google Places and send the ones you pick to your manager as lead requests.',
      alreadyRequested: 'Request pending',
      requestSelected: 'Send Requests ({count})',
      requesting: 'Sending...',
      requestSuccess: '{created} requests sent for approval, {skipped} skipped',
      importFailed: 'Import failed',
      discoverLeads: 'Lead Discovery',
    },
    stats: {
      total: 'Total',
      active: 'Active',
      demo: 'Demo',
      customer: 'Customer',
    },
    salesFunnel: {
      title: 'Sales Funnel',
      conversion: 'conversion',
    },
    statuses: {
      Yeni: 'New',
      'İletişime Geçildi': 'Contacted',
      'Takip Bekliyor': 'Follow-up Pending',
      'Demo Gönderildi': 'Demo Sent',
      'Görüşme Planlandı': 'Meeting Scheduled',
      'Teklif Verildi': 'Quote Sent',
      Müşteri: 'Customer',
      Olumsuz: 'Negative',
      'Cevap Yok': 'No Response',
    },
    priorities: {
      yuksek: 'High',
      orta: 'Medium',
      dusuk: 'Low',
    },
    requestsPage: {
      pending: 'Pending',
      approved: 'Approved',
      rejected: 'Rejected',
      all: 'All',
      statusPending: 'Pending',
      statusApproved: 'Approved',
      statusRejected: 'Rejected',
      loading: 'Loading requests...',
      emptyOwner: 'No requests in this filter.',
      emptyEmployee: 'You have not submitted any requests yet.',
      business: 'Business',
      category: 'Category',
      priority: 'Priority',
      status: 'Status',
      submittedAt: 'Submitted',
      actions: 'Actions',
      review: 'Review',
    },
    analyticsPage: {
      loading: 'Loading analytics...',
      noFunnelData: 'Not enough data yet. The sales funnel will appear as you add customers.',
      stageSuccessRates: 'Stage Success Rates',
      records: 'records',
      fromPreviousStage: 'From previous stage',
      toNextStage: 'To next stage',
      withinTotal: 'Within total',
      topCity: 'Top city',
      sales: 'sales',
      noCityData: 'No city data found. Add cities to customer records.',
      topCategory: 'Top category',
      noCategoryData: 'No category data found.',
      topHour: 'Most effective hour',
      messages: 'messages',
      noHourData: 'No hour data found.',
      topDay: 'Most effective day',
      noDayData: 'No day data found.',
      responseRate: 'response rate',
      dailyContactTitle: 'Daily contacts',
      dailyContactTotal: 'Total contacts',
      dailyContactHint: 'Counts leads with first message date or message / call / demo activity on that day.',
      dailyContactEmpty: 'No contact records for this date.',
      dailyContactPeople: 'people',
      pickDate: 'Date',
    },
    revenue: {
      loading: 'Loading revenue data...',
      notFound: 'Revenue data not found.',
      loadFailed: 'Could not load revenue data.',
      retry: 'Try again',
      totalRevenue: 'Amount received',
      thisMonth: 'This month',
      thisYear: 'This year',
      allTime: 'All time',
      avgSale: 'Average payment',
      salesCount: 'Payments',
      monthlyRevenue: 'Monthly revenue',
      dailyRevenue: 'Daily revenue',
      noSalesYet: 'No recorded payments in this period.',
      categoryRevenue: 'Revenue by category',
      noCategorySales: 'No category revenue in this period.',
      sales: 'payments',
      recentSales: 'Payments',
      noRecentSales: 'No payments in this period.',
      business: 'Business',
      category: 'Category',
      city: 'City',
      amount: 'Amount',
      date: 'Date',
      offer: 'Offer',
      received: 'Received',
      remaining: 'Remaining',
      year: 'Year',
      month: 'Month',
      allMonths: 'Full year',
      previous: 'Previous period',
      next: 'Next period',
      vsPrevious: 'vs previous period',
      emptyHint: 'Amounts added as “Amount received” on a customer card appear here.',
      payments: 'payments',
      offered: 'Offer total',
    },
  },
};
