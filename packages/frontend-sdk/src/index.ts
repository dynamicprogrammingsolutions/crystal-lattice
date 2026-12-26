export type { MessageRole, ApiMessage, IndexedMessage } from "./types/messages";
export type { AgentDescriptor } from "./types/agents";
export type { AgentPluginEntry } from "./types/agentPlugins";
export { normalizeAgentPluginEntries } from "./types/agentPlugins";

export { buildDisplayFollowupActionElement } from "./plugins/displayFollowupAction";

export type {
  SessionSummary,
  SessionSummaryPresentation,
} from "./types/sessions";

export type {
  JsonPrimitive,
  JsonProjectionOptions,
  JsonValue,
  MessageDataQueryParams,
  MessageDataQueryResult,
  ProjectedApiMessage,
  ProjectedIndexedMessage,
  ProjectedMessageQueryDocument,
  ProjectedSessionQueryDocument,
  ProjectedSessionSummary,
  SessionDataQueryParams,
  SessionDataQueryResult,
} from "./types/sessionDataQuery";

export type { SessionPluginEntry } from "./types/sessionPlugins";

export type {
  BaseEvent,
  SessionCreatedEvent,
  FinalEvent,
  MessageAppendedEvent,
  MessageModifiedEvent,
  MessagesDeletedEvent,
  ToolResultsEvent,
  RequestCompletedEvent,
  RequestStartedEvent,
  ErrorEvent,
  AssistantMessageEvent,
  PartialEvent,
  CheckpointEvent,
  Event,
} from "./types/events";

export type {
  ApplicationNotification,
  ApplicationNotificationEvent,
} from "./types/applicationNotifications";

export type { UiSchemaElement, ConfigSchemaEntry } from "./types/uiSchema";

export type {
  ActionInputParam,
  ApplicationActionDefinition,
  ApplicationActionUiElement,
  ActionUiElement,
  ActionMutations,
  ActionUiEffects,
  RefreshUiEffects,
  ActionDisplayOpenUrlAction,
  ActionDisplayCopyTextAction,
  ActionDisplayRunActionAction,
  ActionDisplayInvokeUiElementAction,
  ActionDisplayDismissAction,
  ActionDisplayDownloadAttachmentAssetAction,
  ActionDisplayFollowupAction,
  ActionDisplayFormPayload,
  ActionDisplayPayload,
  StandardActionResult,
  SessionListFieldElement,
  ApplicationUiElement,
  ExecuteActionResponseOk,
  ExecuteActionResponseError,
  ExecuteActionResponse,
} from "./types/plugins";

export {
  extractByPath,
  renderTemplate,
  formatValueForElement,
  coerceValueForElement,
  normalizeSelectOptions,
  filterFooterElements,
  filterStatusBarElements,
  evaluateCondition,
} from "./utils/uiSchema";
export type { NormalizedSelectOption } from "./utils/uiSchema";

export {
  selectDisplayContent,
  selectSingleLineContent,
} from "./utils/messages";

export { parseOptionalInt, parseIndexRangeText } from "./utils/range";
export { generateIdempotencyKey } from "./utils/idempotency";
export { selectAttachmentPreviewUrl } from "./attachments/preview";
export type { AttachmentDraftStatus } from "./attachments/draftStatus";
export {
  isAttachmentDraftBlocking,
  attachmentDraftStatusLabel,
} from "./attachments/draftStatus";

export type {
  Transport,
  HttpMethod,
  PathPrefixTimeoutRule,
  TransportTimeoutRule,
} from "./transport/transport";

export type { KeyValueStore } from "./storage/keyValueStore";
export type {
  SessionScopedMessagesCacheEntry,
  SessionScopedMessagesBySession,
  SessionScopedMessagesCache,
  SessionScopedMessagesCacheIndexEntry,
  SessionScopedMessagesCacheHydrationResult,
} from "./storage/sessionScopedMessagesCache";

export { FetchTransport } from "./transport/fetchTransport";
export { MessageTransport } from "./transport/messageTransport";
export {
  MessageRequestHandler,
  REFUSED_MESSAGE_ERROR,
} from "./transport/messageRequestHandler";
export type { IncomingRequest } from "./transport/messageRequestHandler";
export { parseHttpUrl } from "./transport/httpUrl";
export type {
  MessageTransportChannel,
  MessageTransportRequestMessage,
  MessageTransportCancelMessage,
  MessageTransportOutgoingMessage,
  MessageTransportReplyMessage,
} from "./transport/messageTransport";
export { BridgeTransport } from "./transport/bridgeTransport";
export {
  bridgeAuthenticationProfileId,
  createBridgeConnectionTransport,
} from "./transport/bridgeConnectionTransport";
export {
  normalizeBridgeAddress,
  deriveBridgeWebSocketUrl,
} from "./transport/bridgeAddress";
export type {
  BridgeConnectionTransport,
  BridgeConnectionTransportOptions,
  BridgeAccessTokenProvider,
  BridgeAuthenticationDescriptor,
  BridgeAuthenticationMode,
  BridgePairingMode,
  BridgeTransportMode,
} from "./transport/bridgeConnectionTransport";
export {
  discoverBridgeAuthentication,
  HttpBridgeTransport,
  deriveBridgeHttpBaseUrl,
} from "./transport/httpBridgeTransport";
export {
  HybridBridgeTransport,
  isLegacyEventRequest,
} from "./transport/hybridBridgeTransport";
export {
  CloudTransport,
  formatCloudConnectionLink,
  parseCloudConnectionLink,
} from "./transport/cloudTransport";
export {
  ATTEMPT_LIFETIME_MS,
  LOGIN_TIMEOUT_MS,
  BridgeLoginManager,
  bridgeLoginProfile,
  checkedProviderEndpoint,
  checkedReturnAddress,
  createMemoryAttemptStore,
  createMemoryCredentialStore,
  noRedirect,
} from "./bridgeAuth/bridgeLogin";
export type {
  BeginLoginOptions,
  BridgeAccountState,
  BridgeAccountStatus,
  BridgeCredentialStore,
  BridgeLoginAttempt,
  BridgeLoginAttemptStore,
  BridgeLoginHistory,
  BridgeLoginOptions,
  BridgeLoginRequest,
  BridgePkce,
  BridgeRedirectHandler,
  LoginOptions,
  StoredBridgeCredential,
} from "./bridgeAuth/bridgeLogin";
export {
  bridgeTokenClaims,
  isLoopbackHost,
  loginProfileId,
  tokenMatchesBridgeProfile,
} from "./bridgeAuth/bridgeLoginProfile";
export {
  createBridgeAccount,
  describeAccountError,
} from "./bridgeAuth/bridgeAccount";
export type {
  AccountStatus,
  BridgeAccount,
  BridgeAccountSnapshot,
  BridgeAuthorization,
  BridgeControlOptions,
  BridgeControlPort,
  BridgeLoginPort,
} from "./bridgeAuth/bridgeAccount";
export { createHostBridgeService } from "./bridgeAuth/hostBridgeAccount";
export { answerBridgeCall, readBridgeCall } from "./bridgeAuth/bridgeCalls";
export type { BridgeCall, BridgeReply } from "./bridgeAuth/bridgeCalls";
export type {
  HostBridgeService,
  HostBridgeServiceOptions,
  HostRedirectHandler,
  PageBridgeRequests,
} from "./bridgeAuth/hostBridgeAccount";
export type {
  BridgeLoginProfile,
  BridgeTokenClaims,
} from "./bridgeAuth/bridgeLoginProfile";

export type {
  BridgeServer,
  WebSocketLike,
  WebSocketFactory,
} from "./transport/bridgeTransport";
export type { CloudConnectionLink } from "./transport/cloudTransport";

export type { Subscribable, Unsubscribe } from "./util/subscribable";
export { SimpleSubscribable } from "./util/subscribable";

export type { AgentsControllerState } from "./agents/agentsController";
export {
  AgentsController,
  invalidateAgentsCache,
  normalizeAgentDescriptors,
  pickDefaultAgentId,
} from "./agents/agentsController";

export type {
  PollingStatus,
  PollingEventSourceOptions,
} from "./events/pollingEventSource";
export { PollingEventSource } from "./events/pollingEventSource";
export {
  isApplicationNotificationEvent,
  mergeApplicationNotificationEvents,
} from "./notifications/applicationNotifications";
export type { ApplicationNotificationsState } from "./notifications/applicationNotificationsController";
export { ApplicationNotificationsController } from "./notifications/applicationNotificationsController";
export type {
  NotificationSeverity,
  NotificationExpectedRevision,
  NotificationOperation,
  NotificationRetention,
  NotificationStatus,
  SessionNotification,
  SessionNotificationEvent,
  SessionNotificationStatus,
} from "./types/notifications";
export {
  dismissSessionNotificationLocally,
  isSessionNotification,
  isSessionNotificationEvent,
  mergeSessionNotificationEvents,
  observeSessionNotificationUiEffects,
  selectPendingSessionNotifications,
  selectSessionNotifications,
} from "./notifications/sessionNotifications";
export { isNotificationTtlElapsed } from "./notifications/notificationRetention";
export {
  isActiveNotification,
  isNewerNotification,
  notificationExpectedRevision,
} from "./notifications/notificationLifecycle";
export type {
  NotificationDismissalCacheEntry,
  NotificationDismissalCacheState,
  NotificationDismissalObservation,
  NotificationDismissalObservationResult,
  NotificationDismissalScope,
  NotificationDismissalScopeKey,
} from "./notifications/notificationDismissalCache";
export {
  NotificationDismissalCache,
  notificationDismissalRevisionKey,
} from "./notifications/notificationDismissalCache";

export type {
  PluginsResult,
  PluginsRegistryState,
} from "./plugins/pluginsRegistry";
export { PluginsRegistry } from "./plugins/pluginsRegistry";
export type { SessionScopedActionUiType } from "./plugins/actionSources";
export {
  mergeSessionScopedActionElements,
  selectSessionScopedActionElements,
} from "./plugins/actionSources";

export type {
  ActionEffect,
  RunActionResult,
  RunActionContext,
  RunActionEffectsOptions,
} from "./plugins/actionRunner";
export {
  runApplicationAction,
  getRunActionErrorMessage,
} from "./plugins/actionRunner";
export type {
  RefreshUiEffect,
  RefreshUiInvalidation,
} from "./plugins/uiEffects";
export {
  acknowledgeRefreshUiEffect,
  emitRefreshUiEffects,
  NotificationUiEffectObserver,
  parseRefreshUiEffects,
  subscribeRefreshUiEffects,
  subscribeSessionRefreshInvalidations,
  subscribeSessionsListRefreshInvalidations,
} from "./plugins/uiEffects";
export {
  applicationActionKey,
  buildApplicationActionsByKey,
  normalizeApplicationActionElements,
} from "./plugins/applicationActions";
export type { ApplicationActionDiagnostic } from "./plugins/applicationActions";
export {
  acknowledgeApplicationActionsInvalidated,
  emitApplicationActionsInvalidated,
  subscribeApplicationActionsInvalidated,
} from "./plugins/applicationActionsInvalidation";
export type { ParsedActionDeepLink } from "./plugins/actionDeepLinks";
export { parseActionDeepLink } from "./plugins/actionDeepLinks";
export { createActionDeepLinkHandler } from "./plugins/actionDeepLinkRouting";
export type {
  ActionDeepLinkHandlerOptions,
  ActionDeepLinkRoutingResult,
} from "./plugins/actionDeepLinkRouting";
export type {
  ApplicationBrowserAuthElement,
  SessionBrowserAuthActionBinding,
  SessionBrowserAuthAttemptBinding,
  SessionBrowserAuthCallbackBinding,
  SessionBrowserAuthDiagnostic,
  SessionBrowserAuthElement,
  SessionBrowserAuthForeground,
  SessionBrowserAuthLoopbackReceiver,
  SessionBrowserAuthNormalizationOptions,
  SessionBrowserAuthNormalizationResult,
  SessionBrowserAuthPresentation,
  SessionBrowserAuthStartBinding,
} from "./plugins/sessionBrowserAuth";
export {
  normalizeSessionBrowserAuthElements,
  resolveApplicationBrowserAuthElement,
  resolveInvokedSessionBrowserAuthElement,
} from "./plugins/sessionBrowserAuth";
export type {
  PreparedSessionBrowserAuthReceiver,
  SessionBrowserAuthControllerOptions,
  SessionBrowserAuthFlowSnapshot,
  SessionBrowserAuthFlowStatus,
  SessionBrowserAuthNativeAdapter,
  SessionBrowserAuthNativeAvailability,
  SessionBrowserAuthNativeEvent,
  StartSessionBrowserAuthOptions,
} from "./plugins/sessionBrowserAuthController";
export {
  SessionBrowserAuthController,
  UnavailableSessionBrowserAuthNativeAdapter,
} from "./plugins/sessionBrowserAuthController";
export type {
  ActionDisplayHost,
  ActionDisplaySurface,
} from "./plugins/actionDisplayPolicy";
export { normalizeActionDisplayForSurface } from "./plugins/actionDisplayPolicy";
export type {
  DisplayEnvelope,
  DisplayOwnership,
  DisplayPresentation,
  DisplayPresentationHost,
  DisplaySourceKind,
} from "./plugins/displayPresentation";
export {
  classifyDisplayEnvelope,
  displayEnvelopeLifecycleKey,
  displayEnvelopeRevisionKey,
  emitDisplayPresentation,
  normalizeDisplayEnvelope,
  normalizeDisplayEnvelopeForHost,
  subscribeDisplayPresentation,
} from "./plugins/displayPresentation";
export type {
  ComposerAttachmentUiElement,
  SessionAssetRef,
  StoredAttachmentAssetDescriptor,
  DownloadedAttachmentPayload,
} from "./plugins/attachmentActions";
export {
  DEFAULT_ATTACHMENT_ACTION_OWNER,
  SESSION_ASSET_ATTACHMENTS_PLUGIN_ID,
  STORE_ATTACHMENT_ACTION_ID,
  DELETE_ATTACHMENT_ACTION_ID,
  DOWNLOAD_ATTACHMENT_ACTION_ID,
  selectSessionAssetId,
  resolveAttachmentActionPluginId,
  storeSessionAttachment,
  deleteSessionAttachment,
  downloadSessionAttachment,
} from "./plugins/attachmentActions";

export type { SessionsControllerState } from "./sessions/sessionsController";
export { SessionsController } from "./sessions/sessionsController";

export type { SessionContextControllerState } from "./sessions/sessionContextController";
export { SessionContextController } from "./sessions/sessionContextController";

export type {
  SessionListFieldGroups,
  SessionListPresentation,
} from "./sessions/sessionListPresentation";
export {
  groupSessionListFields,
  deriveSessionListPresentation,
  deriveSessionListPresentationFromGroups,
} from "./sessions/sessionListPresentation";
export type {
  ActionDialog,
  ActionDialogInput,
  ActionDialogKind,
  ActionDialogPrefillContext,
  NormalizationResult,
  SessionListActionElement,
  SessionListActionPresentation,
  SessionListContractDiagnostic,
  SessionListListRichUi,
  SessionListOrderSpec,
  SessionListPathResult,
  SessionListRichAppearance,
  SessionListRichUiBase,
  SessionListRichUi,
  SessionListRichActionPlacement,
  SessionListToggleRichUi,
  SemanticTone,
  UnknownSessionListRichUi,
} from "./sessions/sessionListContracts";
export {
  SESSION_LIST_RICH_ACTION_PLACEMENTS,
  buildActionDialogInitialValues,
  formatSessionListFieldValue,
  normalizeSessionListActionElement,
  normalizeSessionListFieldElement,
  normalizeSessionListOrderSpec,
  resolveActionDialogInitialValue,
  resolveSessionListActionPresentation,
  resolveSessionListPath,
} from "./sessions/sessionListContracts";
export type {
  SessionListRichActionKind,
  SessionListRichActionState,
  SessionListRichListState,
  SessionListRichToggleState,
} from "./sessions/sessionListRichActions";
export {
  DEFAULT_SESSION_LIST_RICH_ACTION_PLACEMENTS,
  SESSION_LIST_RICH_ACTION_KINDS,
  buildSessionListRichListDialogValues,
  getDefaultPinnedSessionListActionKeys,
  getSessionListRichActionPlacements,
  isSessionListRichActionPlacedAt,
  orderPinnedSessionListActionKeys,
  resolveSessionListRichActionState,
  resolveSessionListRichValue,
  selectSessionListRichActionForPlacement,
} from "./sessions/sessionListRichActions";
export type {
  SessionListFilterElement,
  SessionListFilterEvaluation,
  SessionListFilterMatch,
  SessionListFilterSchema,
  SessionListFilterType,
  SessionListFilterValues,
  SessionListOption,
  SessionListOptionTone,
  SessionListOptionValue,
} from "./sessions/sessionListFilters";
export {
  FRONTEND_FALLBACK_SESSION_SEARCH_ID,
  countActiveSessionListFilters,
  createSessionListFilterValues,
  evaluateSessionListFilters,
  inactiveSessionListFilterValue,
  isSessionListFilterActive,
  normalizeSessionListFilterSchema,
  reconcileSessionListFilterValues,
  validateSessionListFilterValue,
  withFrontendFallbackSessionSearch,
} from "./sessions/sessionListFilters";

export type {
  ChatControllerState,
  StreamingRow,
  RequestErrorState,
} from "./chat/chatController";
export {
  ChatController,
  DEFAULT_HISTORY_RANGE,
  isRangeSelectsNoMessagesError,
} from "./chat/chatController";

export {
  selectLastAssistantMessage,
  deriveChatStatusBarParts,
} from "./chat/presentation";
export type {
  TranscriptRangeControlAction,
  TranscriptRangeControlInput,
  TranscriptRangePlan,
  TranscriptRangeControlButton,
  TranscriptRangeControlPresentation,
} from "./chat/messageRangeControls";
export {
  getTranscriptRangeControlPresentation,
  planTranscriptRangeControlAction,
} from "./chat/messageRangeControls";
export type {
  TranscriptRangeResponseContext,
  TranscriptRangeRestoreAnchor,
  TranscriptViewportAnchorCandidate,
} from "./chat/transcriptRangeNavigation";
export { selectTranscriptRangeRestoreAnchor } from "./chat/transcriptRangeNavigation";

export type { SessionUiSchemaControllerState } from "./uiSchema/sessionUiSchemaController";
export { SessionUiSchemaController } from "./uiSchema/sessionUiSchemaController";

export type { SessionApplicationUiSchemaControllerState } from "./uiSchema/sessionApplicationUiSchemaController";
export { SessionApplicationUiSchemaController } from "./uiSchema/sessionApplicationUiSchemaController";

export type {
  ChatRichUiPlacement,
  SessionSettingsActionAnchor,
  ConfigCustomValue,
  ConfigDropdownPresentation,
  ConfigDropdownSuggestion,
  ConfigDropdownSuggestionEngine,
  ConfigRichDropdownUi,
  ConfigRichToggleUi,
  ConfigRichUi,
  ConfigRichUiBase,
  ConfigRichUiControl,
  ConfigRichUiElement,
  RichDropdownOption,
  RichToggleOption,
  RichUiDiagnostic,
  RichUiNormalizationResult,
  SessionActionRichUiElement,
  UnknownConfigRichUi,
} from "./uiSchema/richUi";
export {
  CHAT_RICH_UI_PLACEMENTS,
  createConfigDropdownSuggestionEngine,
  getDefaultPinnedConfigRichUiKeys,
  getSessionActionRichUiPlacements,
  getSessionSettingsActionAnchor,
  isSessionActionPlacedAt,
  normalizeConfigDropdownPresentation,
  normalizeConfigRichUiElement,
  normalizeSessionActionRichUiElement,
  normalizeSessionActionRichUiElements,
  resolveConfigRichUiMenuStateLabel,
  resolveConfigRichToggleOption,
  selectConfigRichUiControls,
} from "./uiSchema/richUi";

export type {
  SessionSettingsControllerState,
  SessionSettingsStatusTone,
} from "./sessionSettings/sessionSettingsController";
export { SessionSettingsController } from "./sessionSettings/sessionSettingsController";
export type {
  ServerSettingsControllerState,
  ServerSettingsStatusTone,
} from "./serverSettings/serverSettingsController";
export { ServerSettingsController } from "./serverSettings/serverSettingsController";
export type { ServerSettingsInvalidationEvent } from "./serverSettings/serverSettingsInvalidation";
export {
  emitServerSettingsInvalidated,
  subscribeServerSettingsInvalidated,
} from "./serverSettings/serverSettingsInvalidation";

export type { SessionUiSchemaInvalidationEvent } from "./uiSchema/sessionUiSchemaInvalidation";
export {
  emitSessionUiSchemaInvalidated,
  subscribeSessionUiSchemaInvalidated,
} from "./uiSchema/sessionUiSchemaInvalidation";

export type {
  AgentBackend,
  BackendCapabilities,
  ListMessagesResult,
  FeatureCompletion,
} from "./backend/backend";

export { RestAgentBackend } from "./backend/restBackend";

export type {
  SavedBridgeUrl,
  ConnectionKind,
  BaseConnectionRecord,
  ManualConnectionRecord,
  DiscoveryConnectionRecord,
  BridgeConnectionRecord,
  CloudConnectionRecord,
  EmbeddedConnectionRecord,
  ConnectionRecord,
} from "./connections/types";
export type {
  ConnectionSessionStatusReader,
  ConnectionSessionStatusResult,
} from "./connections/sessionStatusReader";
export type {
  SessionRequestStatus,
  SessionRequestStatusBasis,
  SessionRequestStatusSnapshot,
  SessionRequestStatusState,
} from "./types/sessionRequestStatus";
export { normalizeSessionRequestStatusSnapshot } from "./types/sessionRequestStatus";

export {
  CONNECTIONS_STORAGE_KEY,
  loadConnections,
  saveConnections,
} from "./connections/store";
export {
  SAVED_BRIDGES_STORAGE_KEY,
  loadSavedBridgeUrls,
  saveSavedBridgeUrls,
} from "./connections/savedBridges";
export {
  SESSION_SCOPED_MESSAGES_CACHE_INDEX_KEY,
  SESSION_SCOPED_MESSAGES_CACHE_ENTRY_KEY_PREFIX,
  getSessionScopedMessagesCacheEntryKey,
  loadSessionScopedMessagesCache,
  persistSessionScopedMessagesCacheEntry,
  deleteSessionScopedMessagesCacheEntry,
  deleteConnectionSessionScopedMessagesCacheEntries,
  clearSessionScopedMessagesCache,
} from "./storage/sessionScopedMessagesCache";
