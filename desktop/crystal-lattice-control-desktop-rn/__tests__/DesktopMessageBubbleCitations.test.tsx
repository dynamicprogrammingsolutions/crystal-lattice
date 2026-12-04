import React from 'react';
import {
  fireEvent,
  render,
  waitFor,
} from '@testing-library/react-native';
import { Linking } from 'react-native';
import { ThemeProvider } from '@crystal-lattice/frontend-rn-components';

import DesktopMessageBubble from '../src/chat/DesktopMessageBubble';
import { buildDesktopTheme } from '../src/theme/buildDesktopTheme';

function renderBubble() {
  return render(
    <ThemeProvider theme={buildDesktopTheme(null)}>
      <DesktopMessageBubble
        index={7}
        message={{
          role: 'assistant',
          content: 'A cited answer.',
          metadata: {
            url_citations: [
              {
                url: 'https://example.com/citation',
                title: 'Official citation',
                content: 'Relevant cited passage.',
              },
            ],
            web_search_sources: [
              {
                url: 'https://example.com/source',
                title: 'Consulted source',
                snippet: 'Search-result summary.',
              },
            ],
          },
        }}
      />
    </ThemeProvider>,
  );
}

test('renders provider citations and expandable search sources like mobile', async () => {
  const openUrl = jest
    .spyOn(Linking, 'openURL')
    .mockResolvedValue(undefined as never);
  const screen = renderBubble();

  expect(screen.getByText('Citations')).toBeTruthy();
  expect(screen.getByText('1. Official citation')).toBeTruthy();
  expect(screen.getByText('https://example.com/citation')).toBeTruthy();
  expect(screen.getByText('Relevant cited passage.')).toBeTruthy();

  fireEvent.press(screen.getByTestId('assistant-citation-7-0'));
  await waitFor(() => {
    expect(openUrl).toHaveBeenCalledWith('https://example.com/citation');
  });

  expect(screen.getByText('Sources (1)')).toBeTruthy();
  expect(
    screen.getByText('Consulted sources hidden (tap chevron to expand).'),
  ).toBeTruthy();
  expect(screen.queryByText('1. Consulted source')).toBeNull();

  fireEvent.press(
    screen.getByTestId('assistant-web-sources-disclosure-7'),
  );

  expect(screen.getByText('1. Consulted source')).toBeTruthy();
  expect(screen.getByText('https://example.com/source')).toBeTruthy();
  expect(screen.getByText('Search-result summary.')).toBeTruthy();

  openUrl.mockRestore();
});