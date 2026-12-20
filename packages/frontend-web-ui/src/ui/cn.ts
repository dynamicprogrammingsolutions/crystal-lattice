import { createCn } from 'cn/config';

import { TEXT_ROLES, toKebabCase } from '../theme/typography';

/**
 * The class merge of this UI's components.
 *
 * It knows the text roles as what they are: sizes. A merge that is told
 * nothing takes `text-cl-small` for a color, because it is not one of the
 * sizes it knows: it keeps both `text-sm` and `text-cl-small`, and whichever
 * rule comes later in the stylesheet wins. With the roles declared here, a
 * role replaces another size, and the last one given wins.
 */
const ROLE_SIZES = Object.keys(TEXT_ROLES).map((role) => `cl-${toKebabCase(role)}`);

export const cn = createCn({
  extend: {
    classGroups: { 'font-size': [{ text: ROLE_SIZES }] },
  },
});
