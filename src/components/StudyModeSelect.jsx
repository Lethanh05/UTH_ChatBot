import { useLocale } from '../lib/useLocale';

const options = [
  ['auto', 'studyModeAuto'],
  ['explain', 'studyModeExplain'],
  ['hint', 'studyModeHint'],
  ['solution', 'studyModeSolution'],
  ['practice', 'studyModePractice'],
  ['summary', 'studyModeSummary'],
  ['plan', 'studyModePlan'],
];

export default function StudyModeSelect({ value, onChange, disabled }) {
  const { t } = useLocale();

  return (
    <label className="study-mode-control">
      <span>{t('studyModeLabel')}</span>
      <select value={value} onChange={(event) => onChange(event.target.value)} disabled={disabled}>
        {options.map(([mode, label]) => <option key={mode} value={mode}>{t(label)}</option>)}
      </select>
    </label>
  );
}
