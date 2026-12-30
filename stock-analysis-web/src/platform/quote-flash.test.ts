import { describe, expect, it } from 'vitest'
import { resolveTickDirection, splitChangedSuffix } from './quote-flash'

describe('quote-flash', () => {
  it('highlights only the trailing changed digits when digit count is unchanged', () => {
    expect(splitChangedSuffix('12,821.85', '12,821.99')).toEqual({
      prefix: '12,821.',
      changed: '99',
    })
    expect(splitChangedSuffix('12,821.90', '12,821.95')).toEqual({
      prefix: '12,821.9',
      changed: '5',
    })
    expect(splitChangedSuffix('12,821.99', '12,822.10')).toEqual({
      prefix: '12,82',
      changed: '2.10',
    })
  })

  it('highlights the full number when character length shifts across columns', () => {
    expect(splitChangedSuffix('99.98', '100.02')).toEqual({
      prefix: '',
      changed: '100.02',
    })
    expect(splitChangedSuffix('1,000.05', '999.95')).toEqual({
      prefix: '',
      changed: '999.95',
    })
  })

  it('produces no changed segment when formatted text is identical or empty', () => {
    expect(splitChangedSuffix('11.28', '11.28')).toEqual({
      prefix: '11.28',
      changed: '',
    })
    expect(splitChangedSuffix('', '11.28')).toEqual({
      prefix: '11.28',
      changed: '',
    })
  })

  it('resolves tick direction only for finite numeric changes', () => {
    expect(resolveTickDirection(12821.85, 12821.99)).toBe('up')
    expect(resolveTickDirection(12821.99, 12821.70)).toBe('down')
    expect(resolveTickDirection(12821.99, 12821.99)).toBeNull()
    expect(resolveTickDirection(null, 12821.99)).toBeNull()
    expect(resolveTickDirection(12821.99, undefined)).toBeNull()
    expect(resolveTickDirection(Number.NaN, 12821.99)).toBeNull()
  })
})
