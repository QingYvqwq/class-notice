import { describe, expect, it } from 'vitest'

import {
  BUILT_IN_TEMPLATES,
  createCustomTemplate,
  normalizeCustomTemplates,
} from './templates'

describe('notification templates', () => {
  it('provides non-empty built-in presets', () => {
    expect(BUILT_IN_TEMPLATES.length).toBeGreaterThanOrEqual(4)
    for (const template of BUILT_IN_TEMPLATES) {
      expect(template.name.length).toBeGreaterThan(0)
      expect(template.title.length).toBeGreaterThan(0)
      expect(template.builtIn).toBe(true)
    }
  })

  it('normalizes valid custom templates and drops corrupt entries', () => {
    const result = normalizeCustomTemplates([
      {
        id: 'custom-1',
        name: '周会提醒',
        title: '周一班会',
        body: '周一 16:00 班会',
        category: 'temporary',
        priority: 'important',
      },
      { name: '', title: '无名称' },
      { name: '错误分类', title: '标题', category: 'unknown', priority: 'normal' },
      'not-an-object',
    ])
    expect(result).toHaveLength(1)
    expect(result[0]).toMatchObject({
      id: 'custom-1',
      name: '周会提醒',
      builtIn: false,
    })
  })

  it('deduplicates templates by id', () => {
    const template = {
      id: 'custom-same',
      name: '同名模板',
      title: '标题',
      body: '',
      category: 'other',
      priority: 'normal',
    }
    expect(normalizeCustomTemplates([template, template])).toHaveLength(1)
  })

  it('creates a trimmed custom template and rejects missing title', () => {
    const template = createCustomTemplate({
      name: '  我的模板  ',
      title: '  标题  ',
      body: '正文',
      category: 'teaching',
      priority: 'normal',
    })
    expect(template?.name).toBe('我的模板')
    expect(template?.title).toBe('标题')
    expect(
      createCustomTemplate({
        name: '模板',
        title: '   ',
        body: '',
        category: 'teaching',
        priority: 'normal',
      }),
    ).toBeNull()
  })
})
