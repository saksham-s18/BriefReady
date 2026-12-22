import { Dialog } from './Dialog'

export function LimitsDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <Dialog title="Limits and privacy" open={open} onClose={onClose}>
      <h3>How often it is wrong</h3>
      <p>
        We tested the checks on written examples with some deliberately wrong suggestions. The first
        two rows are messages the rules had never seen. The last is the set they were tuned on, so
        it flatters them.
      </p>
      <table>
        <thead>
          <tr>
            <th>Test set</th>
            <th>Wrongly confirmed</th>
            <th>Wrongly marked unclear</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>Unseen, second set</td>
            <td>20 of 62</td>
            <td>34 of 76</td>
          </tr>
          <tr>
            <td>Unseen, first set</td>
            <td>11 of 60</td>
            <td>20 of 77</td>
          </tr>
          <tr>
            <td>Tuned set</td>
            <td>0 of 131</td>
            <td>9 of 170</td>
          </tr>
        </tbody>
      </table>
      <p>
        The examples were invented and labelled by AI, in English only. These numbers measure the
        checks, not the AI model that reads the message.
      </p>
      <h3>What happens to the message</h3>
      <p>
        It is sent to Google’s Gemini. If Gemini doesn’t answer, it is also sent to Groq. The
        results page names the model that read it. Our server keeps it in memory for up to two hours
        and has no database. Deleting it removes it from our server at once, but not from the AI
        companies.
      </p>
      <p>
        There are no accounts. Anyone who has an analysis ID could open that analysis, so leave out
        confidential details.
      </p>
    </Dialog>
  )
}
