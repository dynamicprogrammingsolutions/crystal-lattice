import { FetchTransport, RestAgentBackend, type AgentBackend } from '@crystal-lattice/frontend-sdk';

/**
 * The default direct backend: the shared SDK's HTTP transport and REST
 * backend. It works wherever `fetch` can reach the server, which is a browser
 * page that the server's own origin serves.
 */
export function createFetchDirectBackend(baseUrl: string): AgentBackend {
  return new RestAgentBackend({ transport: new FetchTransport({ baseUrl }) });
}
