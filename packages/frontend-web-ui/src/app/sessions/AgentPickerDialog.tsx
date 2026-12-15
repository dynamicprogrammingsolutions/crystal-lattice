import { Button } from '../../ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '../../ui/dialog';

/** One agent the server offers, as the shared SDK describes it. */
export interface AgentOption {
  id: string;
  title: string;
  description: string;
}

export interface AgentPickerDialogProps {
  /** The agents the server offers. A title is the server's display title, or the identifier. */
  agents: readonly AgentOption[];
  open: boolean;
  onCancel: () => void;
  onChoose: (agentId: string) => void;
}

/**
 * Asks which agent a new session uses.
 *
 * The reference applications ask this before creating a session. This UI asks
 * only when the server offers more than one agent, since there is nothing to
 * choose otherwise.
 */
export function AgentPickerDialog({ agents, open, onCancel, onChoose }: AgentPickerDialogProps) {
  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!next) {
          onCancel();
        }
      }}
    >
      <DialogContent data-testid="agent-picker" showCloseButton={false} className="max-w-sm">
        <DialogHeader>
          <DialogTitle>Choose an agent</DialogTitle>
          <DialogDescription>The new session starts with this agent.</DialogDescription>
        </DialogHeader>
        <div className="flex flex-col gap-1">
          {agents.map((agent) => (
            <Button
              key={agent.id}
              variant="secondary"
              className="flex-col items-start gap-0"
              data-testid={`agent-option-${agent.id}`}
              onClick={() => onChoose(agent.id)}
            >
              <span className="font-mono">{agent.title || agent.id}</span>
              {agent.description ? (
                <span className="text-cl-tiny font-normal text-(--cl-text-secondary)">
                  {agent.description}
                </span>
              ) : null}
            </Button>
          ))}
        </div>
        <Button variant="ghost" data-testid="agent-picker-cancel" onClick={onCancel}>
          Cancel
        </Button>
      </DialogContent>
    </Dialog>
  );
}
