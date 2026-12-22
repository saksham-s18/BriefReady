/** Splits one client email into answers to the numbered questions that were sent. */

const NUMBERED = /^\s*(?:q(?:uestion)?\s*)?(\d{1,2})\s*(?:[.):](?!\d)|-(?=\s))\s*(.*)$/i
const QUOTED = /^\s*(?:>\s*)+/
const SIGN_OFF =
  /^\s*(?:thanks|thank you|many thanks|best|best regards|kind regards|regards|cheers|sincerely)\b[^a-z]*$/i
const QUOTE_HEADER = /^\s*(?:On .+ wrote:|-+\s*Original Message\s*-+)\s*$/i

export interface MatchedAnswer {
  /** Position in the email, counted from 0. */
  index: number
  answer: string
}

/**
 * Only explicit numbers are trusted, and they must go up. That way "3. floor" inside an answer to
 * question 5 is not mistaken for question 3. The caller shows the result before saving anything.
 */
export function splitReply(reply: string, questions: string[]): MatchedAnswer[] {
  const answers = new Map<number, string[]>()
  let current = -1
  let ended = false

  for (const line of reply.split(/\r?\n/)) {
    const quoted = QUOTED.test(line)
    const text = line.replace(QUOTED, '')
    const match = NUMBERED.exec(text)
    const index = match ? Number(match[1]) - 1 : -1

    if (match && index > current && index < questions.length) {
      current = index
      ended = false
      // A quoted line is our own question; the answer is what the client typed below it.
      answers.set(index, quoted ? [] : [withoutQuestion(match[2], questions[index])])
      continue
    }
    if (quoted || QUOTE_HEADER.test(line)) continue
    if (SIGN_OFF.test(line)) ended = true
    if (current >= 0 && !ended)
      answers.get(current)?.push(withoutQuestion(line, questions[current]))
  }

  return [...answers]
    .map(([index, lines]) => ({ index, answer: lines.join('\n').trim() }))
    .filter(({ answer }) => answer !== '')
}

/** Clients often type behind or below a copy of the question. */
function withoutQuestion(line: string, question: string): string {
  const text = line.trim()
  return text.toLowerCase().startsWith(question.toLowerCase())
    ? text.slice(question.length).replace(/^\s*[-:–—]?\s*/, '')
    : text
}
