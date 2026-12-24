import { useState } from 'react';
import { CheckCircle2, HelpCircle, RotateCcw, Sparkles, XCircle } from 'lucide-react';
import { Alert, Badge, Button, Card, CardHeader, EmptyState } from '../components/index.js';
import { useToast } from '../hooks/useToast.js';
import { generateQuiz } from '../services/index.js';
import {
  EpisodeSelectionEmptyState,
  WorkspaceHeader,
  useActivePodcast,
} from './workspace/WorkspaceHeader.jsx';
import { getErrorPresentation } from './workspace/workspaceUtils.js';

function normalizeQuestions(data) {
  const raw = Array.isArray(data)
    ? data
    : Array.isArray(data?.questions)
      ? data.questions
      : Array.isArray(data?.quiz?.questions)
        ? data.quiz.questions
        : Array.isArray(data?.items)
          ? data.items
          : [];

  return raw
    .filter((item) => item && typeof item === 'object')
    .map((item, idx) => ({
      id: item.id || `q-${idx}`,
      question: String(item.question || item.prompt || '').trim(),
      options: Array.isArray(item.options)
        ? item.options.map((opt) => (typeof opt === 'string' ? opt : opt?.text || String(opt)))
        : [],
      answer: item.answer ?? item.correct_answer ?? item.correctAnswer ?? null,
      explanation: item.explanation || '',
    }))
    .filter((q) => q.question);
}

function isOptionCorrect(question, option, index) {
  const answer = question.answer;
  if (answer === null || answer === undefined) return false;
  if (typeof answer === 'number') return index === answer;
  const normalizedAnswer = String(answer).trim().toLowerCase();
  const normalizedOption = String(option).trim().toLowerCase();
  if (normalizedAnswer === normalizedOption) return true;
  const letter = String.fromCharCode(97 + index);
  return normalizedAnswer === letter;
}

export function Quiz() {
  const toast = useToast();
  const podcastState = useActivePodcast();
  const { podcastId } = podcastState;

  const [questions, setQuestions] = useState([]);
  const [questionCount, setQuestionCount] = useState(5);
  const [difficulty, setDifficulty] = useState('medium');
  const [selectedAnswers, setSelectedAnswers] = useState({});
  const [submitted, setSubmitted] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [error, setError] = useState(null);

  async function handleGenerate() {
    if (!podcastId) return;
    setIsGenerating(true);
    setError(null);
    setSubmitted(false);
    setSelectedAnswers({});
    try {
      const result = await generateQuiz({
        podcastId,
        options: {
          question_count: Math.max(1, Math.min(20, Number(questionCount) || 5)),
          difficulty,
        },
      });
      const parsed = normalizeQuestions(result.data);
      setQuestions(parsed);
      toast.success('Quiz generated', `${parsed.length} question(s) ready.`);
    } catch (err) {
      setError(getErrorPresentation(err, 'Unable to generate quiz questions.'));
    } finally {
      setIsGenerating(false);
    }
  }

  function handleResetAnswers() {
    setSelectedAnswers({});
    setSubmitted(false);
  }

  const score = questions.reduce((acc, q) => {
    const picked = selectedAnswers[q.id];
    if (picked === undefined) return acc;
    return acc + (isOptionCorrect(q, q.options[picked], picked) ? 1 : 0);
  }, 0);

  return (
    <div className="pv-ws">
      <WorkspaceHeader
        title="Quiz Generator"
        subtitle="Generate comprehension questions from episode content via POST /api/generate/quiz."
        activeModule="quiz"
        podcastState={podcastState}
        showEpisodeSelector
        showModuleNav={Boolean(podcastId)}
      />

      {!podcastId ? (
        <EpisodeSelectionEmptyState podcastState={podcastState} />
      ) : (
        <>
          <Card>
            <CardHeader
              title="Episode Quiz"
              subtitle="Questions are generated on demand from the real transcript."
              action={
                <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 'var(--space-2)' }}>
                  <input
                    aria-label="Number of questions"
                    type="number"
                    min={1}
                    max={20}
                    className="pv-input"
                    style={{ width: 68, minHeight: 36 }}
                    value={questionCount}
                    onChange={(e) => setQuestionCount(e.target.value)}
                  />
                  <select
                    aria-label="Quiz difficulty"
                    className="pv-ws-select"
                    style={{ minWidth: 110, minHeight: 36, flex: 'none' }}
                    value={difficulty}
                    onChange={(e) => setDifficulty(e.target.value)}
                  >
                    <option value="easy">Easy</option>
                    <option value="medium">Medium</option>
                    <option value="hard">Hard</option>
                  </select>
                  {questions.length > 0 && (
                    <Button variant="secondary" size="sm" icon={RotateCcw} onClick={handleResetAnswers}>
                      Reset Answers
                    </Button>
                  )}
                  <Button
                    variant="primary"
                    size="sm"
                    icon={Sparkles}
                    loading={isGenerating}
                    onClick={handleGenerate}
                  >
                    Generate Quiz
                  </Button>
                </div>
              }
            />
            {submitted && questions.length > 0 && (
              <Alert variant="success" title={`Score: ${score} / ${questions.length}`}>
                Review the highlighted answers and explanations below.
              </Alert>
            )}
          </Card>

          {error && (
            <Alert variant={error.variant} title={error.title}>
              {error.message}
            </Alert>
          )}

          {questions.length === 0 ? (
            <Card>
              <EmptyState
                icon={HelpCircle}
                title="No quiz generated yet"
                description="Click Generate Quiz above to create multiple-choice questions based on your episode transcript."
              />
            </Card>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
              {questions.map((q, qIdx) => {
                const picked = selectedAnswers[q.id];
                return (
                  <Card key={q.id}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)', marginBottom: 'var(--space-3)' }}>
                      <Badge variant="brand">Question {qIdx + 1}</Badge>
                    </div>
                    <h3 style={{ fontSize: 'var(--text-base)', fontWeight: 700, marginBottom: 'var(--space-4)' }}>
                      {q.question}
                    </h3>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-2)' }}>
                      {q.options.map((opt, optIdx) => {
                        const isSelected = picked === optIdx;
                        const isCorrect = isOptionCorrect(q, opt, optIdx);
                        const classes = [
                          'pv-quiz-option',
                          !submitted && isSelected ? 'pv-quiz-option--selected' : '',
                          submitted && isCorrect ? 'pv-quiz-option--correct' : '',
                          submitted && isSelected && !isCorrect ? 'pv-quiz-option--incorrect' : '',
                        ]
                          .filter(Boolean)
                          .join(' ');

                        return (
                          <button
                            key={optIdx}
                            type="button"
                            className={classes}
                            disabled={submitted}
                            onClick={() =>
                              setSelectedAnswers((prev) => ({ ...prev, [q.id]: optIdx }))
                            }
                          >
                            <span className="font-mono text-xs" style={{ fontWeight: 700 }}>
                              {String.fromCharCode(65 + optIdx)}.
                            </span>
                            <span style={{ flex: 1 }}>{opt}</span>
                            {submitted && isCorrect && <CheckCircle2 size={16} aria-hidden="true" />}
                            {submitted && isSelected && !isCorrect && <XCircle size={16} aria-hidden="true" />}
                          </button>
                        );
                      })}
                    </div>
                    {submitted && q.explanation && (
                      <p className="text-xs text-muted" style={{ marginTop: 'var(--space-3)' }}>
                        <strong>Explanation:</strong> {q.explanation}
                      </p>
                    )}
                  </Card>
                );
              })}

              {!submitted && (
                <div>
                  <Button
                    variant="primary"
                    size="lg"
                    onClick={() => setSubmitted(true)}
                    disabled={Object.keys(selectedAnswers).length === 0}
                  >
                    Check Answers
                  </Button>
                </div>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
