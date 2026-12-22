import assert from 'node:assert/strict'
import { test } from 'node:test'

import { splitReply } from './reply.ts'

const Q = ['How many pages?', 'Who writes the text?', 'What is the budget?', 'Which languages?']

test('numbered answers go to their question', () => {
  assert.deepEqual(splitReply('Hi!\n\n1. Five pages\n2) We will\n3: $4,000\n\nThanks,\nMaya', Q), [
    { index: 0, answer: 'Five pages' },
    { index: 1, answer: 'We will' },
    { index: 2, answer: '$4,000' },
  ])
})

test('skipped questions stay unanswered', () => {
  assert.deepEqual(splitReply('1. Five\n4. English', Q), [
    { index: 0, answer: 'Five' },
    { index: 3, answer: 'English' },
  ])
})

test('answers below quoted questions are found', () => {
  const reply =
    'On Monday Sam wrote:\n> 1. How many pages?\nFive\n>\n> 2. Who writes the text?\nWe do'
  assert.deepEqual(splitReply(reply, Q), [
    { index: 0, answer: 'Five' },
    { index: 1, answer: 'We do' },
  ])
})

test('a copied question is removed from the answer', () => {
  assert.deepEqual(splitReply('1. How many pages? Five\n2. Who writes the text?\nWe do', Q), [
    { index: 0, answer: 'Five' },
    { index: 1, answer: 'We do' },
  ])
})

test('an unanswered original email gives nothing', () => {
  assert.deepEqual(splitReply(Q.map((q, i) => `${i + 1}. ${q}`).join('\n'), Q), [])
  assert.deepEqual(splitReply(Q.map((q, i) => `> ${i + 1}. ${q}`).join('\n'), Q), [])
})

test('numbers that go backwards or too high stay in the answer', () => {
  assert.deepEqual(splitReply('2. We do\n1. draft first\n3. $4,000\n15. March', Q), [
    { index: 1, answer: 'We do\n1. draft first' },
    { index: 2, answer: '$4,000\n15. March' },
  ])
})

test('amounts and dates are not question numbers', () => {
  assert.deepEqual(splitReply('3.5 weeks is fine\n2-3 pages', Q), [])
})

test('text without numbers is not guessed', () => {
  assert.deepEqual(splitReply('Five pages, and we write the text.', Q), [])
})
