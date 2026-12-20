import { Button } from '../../ui/button';
import { Popover, PopoverContent, PopoverDescription, PopoverTitle } from '../../ui/popover';

/** One agent the server offers, as the shared SDK describes it. */
export interface AgentOption {
  id: string;
  title: string;
  description: string;
}

export interface AgentPickerPopoverProps {
  /** The agents the server offers. A title is the server's display title, or the identifier. */
  agents: readonly AgentOption[];
  open: boolean;
  /**
   * The control that asked for the choice, which the popover opens next to:
   * the new-session action of a narrow layout, or the "New session" button of
   * the session list.
   */
  anchor: HTMLElement | null;
  onOpenChange: (open: boolean) => void;
  onChoose: (agentId: string) => void;
}

/**
 * Asks which agent a new session uses.
 *
 * The reference applications ask this before creating a session. This UI asks
 * only when the server offers more than one agent, since there is nothing to
 * choose otherwise. The choice opens next to the control that asked for it.
 */
export function AgentPickerPopover({
  agents,
  open,
  anchor,
  onOpenChange,
  onChoose,
}: AgentPickerPopoverProps) {
  return (
    <Popover open={open} onOpenChange={onOpenChange}>
      <PopoverContent data-testid="agent-picker" anchor={anchor} className="w-64">
        <div className="flex flex-col gap-1">
          <PopoverTitle>Choose an agent</PopoverTitle>
          <PopoverDescription>The new session starts with this agent.</PopoverDescription>
        </div>
        <div className="mt-(--cl-box-padding) flex flex-col gap-1">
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
        <Button
          variant="ghost"
          data-testid="agent-picker-cancel"
          className="mt-(--cl-box-padding)"
          onClick={() => onOpenChange(false)}
        >
          Cancel
        </Button>
      </PopoverContent>
    </Popover>
  );
}
