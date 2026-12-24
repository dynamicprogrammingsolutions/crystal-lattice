# Terminal next-prompt suggestions

Offer an optional prediction of the next user message in the Crystal Lattice terminal composer.

## Requirements checklist

- [ ] After an eligible turn the composer can offer, dismiss or accept a relevant prediction with Tab. Silence and superseded predictions leave the current draft intact.
- [ ] Prediction uses the agreed transcript and provider settings and stays separate from the main agent history until the user sends a message.

Parent Task: tasks/20261220-grok-build-parity/000-main.md

## Independent delivery

The existing terminal composer and a configured model session supply the input and rendering boundary. This feature can be implemented without the Grok Build tool profile, title generation or dashboard summaries. Editor code prediction and ordinary path or command completion are distinct behaviors.

Unified `suggestion.json` shows a tool-free request containing the working directory, task and reply. The predictor requests a short next line or `NONE`. The older Rust implementation contains transcript limits and silence filtering, and sent a 64-token cap and temperature 0.2. Unified omitted both settings. Decide activation, model choice, transcript privacy and inference budget independently.
