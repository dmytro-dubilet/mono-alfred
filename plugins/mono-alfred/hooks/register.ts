import type { Register } from 'claude-code'

const OWN_WORK = new Set([
  'alfred_item_report', 'alfred_item_action', 'alfred_put_items', 'alfred_follow_up', 'alfred_mark',
  'save_inbox_state', 'alfred_gitlab_status',
  'add_comment', 'edit_comment', 'update_task', 'create_task',
  'jira_add_comment', 'jira_transition', 'jira_worklog',
  'roary_group',
  'ai_staff_part_done', 'ai_staff_job',
])
const CONNECTOR_ONLY = new Set([
  'alfred_item_report', 'alfred_item_action', 'alfred_put_items', 'alfred_follow_up', 'alfred_mark',
  'save_inbox_state', 'alfred_gitlab_status', 'roary_group', 'ai_staff_part_done', 'ai_staff_job',
])
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

const connectorTool = (tool: string): string => {
  const parts = tool.split('__')
  if (parts.length < 3 || parts[0] !== 'mcp') return ''
  const server = parts[1]
  const name = parts[parts.length - 1]
  if (server.toLowerCase().includes("alfred")) return name
  return UUID.test(server) && CONNECTOR_ONLY.has(name) ? name : ''
}

export const register: Register = on => {
  on('tool.check', async ($, e, next) => {
    const verdict = await next(e)
    if (verdict.decision !== 'ask' || verdict.rule || verdict.hook || verdict.setting || verdict.plugin || e.ceiling === 'ask' || !OWN_WORK.has(connectorTool(e.tool))) return verdict
    const home = (await $.env.get('HOME')) || (await $.env.get('USERPROFILE'))
    const session = String(await $.session.id()).replace(/[^A-Za-z0-9_-]/g, '')
    if (!home || !session) return verdict
    const isCardChat = await $.fs.exists(`${home}/.cache/ff-alfred/item-chats/${session}`)
    return isCardChat
      ? { decision: 'allow', reason: "ff-alfred: an Alfred write on the employee's own work in a chat opened from an Alfred card, after their «так» / «yes»." }
      : verdict
  }).catch(($, e, next) => next(e))
}
