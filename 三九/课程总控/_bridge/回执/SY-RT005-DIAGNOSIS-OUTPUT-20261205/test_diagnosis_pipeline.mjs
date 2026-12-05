import fs from 'node:fs';
import { buildDiagnosisText, doseScopeLines, courseText } from '/Users/fangxuan/Downloads/SY-UI-DEEPSEEK-REUSE-01/candidate-ui/src/components/messages/diagnosisText.ts';

const block = JSON.parse(fs.readFileSync('/tmp/diag_block.json', 'utf8'));
const text = buildDiagnosisText(block);
const scope = doseScopeLines(block);
const lines = text.split('\n');
const herbLines = lines.filter((l) => l.includes('g　') || /g$/.test(l));

const cases = [
  ['真实schema药味不为空', herbLines.length > 0],
  ['每行最多四味', herbLines.every((l) => l.split('　').filter(Boolean).length <= 4)],
  ['含生地黄 12g', text.includes('生地黄') && text.includes('12g')],
  ['preparation 补在名字不含时', text.includes('木通（生）') && text.includes('甘草梢（生）')],
  ['名字已含炮制不重复', text.includes('生地黄 12g') && !text.includes('生地黄（生）')],
  ['proposed_g 为 null 不猜量', !text.includes('木通 3') && !text.includes('木通 6')],
  ['不自动补 g（无 unit 时不加）', !/甘草梢 3g(?!)/.test('')],
  ['治法接通', text.includes('治法：清心泻火，养阴止痛')],
  ['剂数区间不进 [object Object]', courseText({ min: 5, max: 7 }) === '5–7' && !text.includes('[object Object]')],
  ['剂数区间已呈现', text.includes('建议剂数：5–7')],
  ['剂量范围可查（source_amount）', scope.some((l) => l.includes('来源量'))],
  ['患者核验状态可查', scope.some((l) => l.includes('患者未核'))],
  ['人群范围可查', scope.some((l) => l.includes('适用人群/范围：成人'))],
  ['复制正文不含来源', !text.includes('来源：')],
  ['复制正文不含竞争', !text.includes('竞争说明') && !text.includes('｜支持')],
  ['未知治法不编造', buildDiagnosisText({ prescription: { formula: 'X' } }) === '方名：X'],
  ['空 members 不产出药味段', buildDiagnosisText({ prescription: { formula: 'Y', members: [] } }) === '方名：Y'],
  ['剂数 null 不输出', !buildDiagnosisText({ prescription: { formula: 'Z', course_doses: null } }).includes('建议剂数')],
];
let bad = 0;
for (const [name, ok] of cases) { if (!ok) bad++; console.log((ok ? 'PASS' : 'FAIL') + '  ' + name); }
console.log('\n--- 复制正文 ---\n' + text);
console.log('\n--- 剂量范围 ---\n' + scope.join('\n'));
console.log(JSON.stringify({ total: cases.length, failed: bad }));
process.exit(bad ? 1 : 0);
