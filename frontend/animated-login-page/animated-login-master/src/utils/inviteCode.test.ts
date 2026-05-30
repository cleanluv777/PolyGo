import { describe, it, expect } from 'vitest';
import { generateInviteCode } from './inviteCode';

describe('generateInviteCode', () => {
  it('始终返回 6 位字符串', () => {
    for (let i = 0; i < 100; i++) {
      expect(generateInviteCode()).toHaveLength(6);
    }
  });

  it('所有字符均为数字', () => {
    for (let i = 0; i < 100; i++) {
      expect(generateInviteCode()).toMatch(/^\d{6}$/);
    }
  });

  it('值在 100000–999999 之间', () => {
    for (let i = 0; i < 100; i++) {
      const code = Number(generateInviteCode());
      expect(code).toBeGreaterThanOrEqual(100000);
      expect(code).toBeLessThanOrEqual(999999);
    }
  });
});
