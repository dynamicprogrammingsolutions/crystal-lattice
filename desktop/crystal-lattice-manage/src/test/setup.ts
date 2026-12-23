// Vitest has no global `afterEach`, so the document is cleared here between
// tests; otherwise every test also sees the screens of the tests before it.
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

afterEach(cleanup);
