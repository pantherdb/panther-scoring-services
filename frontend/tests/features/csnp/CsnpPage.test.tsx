import { act, screen, waitFor, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { species as mockedSpecies } from '@/mocks/data/species'
import { createJob } from '@/mocks/jobs'

import { server } from '../../mocks/server'
import { renderRoute } from '../../utils/render'
import { startedJobs } from '../../utils/startedJobs'

const BUILD_DETAILS = /localhost|:\d{4,5}\b|VITE_|API_PROXY|npm |npx |\/usr\/|\/opt\/|[A-Z]:\\/
const PROBLEM = { 'Content-Type': 'application/problem+json' }
const JOB_PATH = /^\/jobs\/[0-9a-f-]{36}$/

const SEQUENCE = '>sp|P02649|APOE_HUMAN\nMKVLWAALLV\nTFLAGCQAKV\n'

function main() {
  return within(screen.getByRole('main'))
}

function sequenceBox() {
  return main().getByLabelText(/protein sequence/i)
}

function substitutionsBox() {
  return main().getByLabelText(/substitutions/i)
}

// The species selector, or the code box when the list can't be loaded: the same label. By role,
// since the selector's open list of options has that label too.
function speciesBox() {
  return (
    main().queryByRole('combobox', { name: /species/i }) ??
    main().getByRole('textbox', { name: /species/i })
  )
}

const HUMAN = 'Homo sapiens (HUMAN)'

// The selector shows HUMAN once the mocked list has loaded.
async function speciesLoaded() {
  await waitFor(() => expect(speciesBox()).toHaveValue(HUMAN))
}

// Clears the selector's text, types `search` in it and clicks the option named `option`. A
// click leaves the chosen species' label in the box, so typing alone would add to it.
async function search(user: ReturnType<typeof renderRoute>['user'], text: string) {
  await speciesLoaded()
  await user.click(speciesBox())
  await user.clear(speciesBox())
  await user.type(speciesBox(), text)
}

async function chooseSpecies(
  user: ReturnType<typeof renderRoute>['user'],
  text: string,
  option: string
) {
  await search(user, text)
  await user.click(await screen.findByRole('option', { name: option }))
}

function submitButton() {
  return main().getByRole('button', { name: /score substitutions/i })
}

type Answer = (() => Response) | undefined

// Answers POST /jobs with `answer`, or, by default, as the mocked API does (a queued csnp
// job), after `gate` resolves. Records each request body.
function serveStart(answer: Answer = undefined, gate: Promise<void> = Promise.resolve()) {
  const bodies: unknown[] = []
  server.use(
    http.post('/api/v1/jobs', async ({ request }) => {
      bodies.push(await request.json())
      await gate
      if (answer) return answer()
      const job = createJob('csnp')
      return HttpResponse.json(job, {
        status: 202,
        headers: { Location: `/api/v1/jobs/${job.id}` },
      })
    })
  )
  return bodies
}

function serveProblem(status: number, body: object) {
  return serveStart(() => HttpResponse.json(body, { status, headers: PROBLEM }))
}

function serveValidationProblem(...errors: { loc: (string | number)[]; msg: string }[]) {
  return serveProblem(422, {
    type: 'about:blank',
    title: 'Unprocessable Content',
    status: 422,
    detail: 'Request validation failed',
    errors: errors.map(error => ({ ...error, type: 'value_error' })),
  })
}

// Fills the form with a valid input. Paste, not type: typing a long sequence is slow.
async function fillValid(user: ReturnType<typeof renderRoute>['user']) {
  await user.click(sequenceBox())
  await user.paste(SEQUENCE)
  await user.click(substitutionsBox())
  await user.paste('L4P c13r\nG12V')
}

describe('the cSNP form', () => {
  it('opens from the home page, with empty boxes and the species HUMAN', async () => {
    const { user, router } = renderRoute('/')

    await user.click(main().getByRole('link', { name: /score coding snps/i }))

    expect(router.state.location.pathname).toBe('/csnp')
    expect(sequenceBox()).toHaveValue('')
    expect(substitutionsBox()).toHaveValue('')
    await speciesLoaded()
    expect(submitButton()).toBeEnabled()
  })

  it("fills every box with the legacy website's example, the species HUMAN included", async () => {
    const { user } = renderRoute('/csnp')
    await chooseSpecies(user, 'muscul', 'Mus musculus (MOUSE)')
    expect(speciesBox()).toHaveValue('Mus musculus (MOUSE)')

    await user.click(main().getByRole('button', { name: /use an example/i }))

    expect((sequenceBox() as HTMLTextAreaElement).value.replace(/\s/g, '')).toMatch(
      /^MKVLWAALLVTFLAGCQAKV.*PVPSDNH$/
    )
    expect((substitutionsBox() as HTMLTextAreaElement).value.split(/\s+/)).toEqual([
      'L46P',
      'C130R',
      'R163C',
      'R176C',
    ])
    expect(speciesBox()).toHaveValue(HUMAN)
  })

  it('says how to separate substitutions, commas included', () => {
    renderRoute('/csnp')

    expect(substitutionsBox()).toHaveAccessibleDescription(/spaces, commas or new lines/i)
  })
})

describe('the client checks', () => {
  it('shows an error on each empty box and sends nothing', async () => {
    const bodies = serveStart()
    const { user, router } = renderRoute('/csnp')
    await speciesLoaded()

    await user.click(submitButton())

    for (const box of [sequenceBox(), substitutionsBox()]) {
      expect(box).toBeInvalid()
    }
    expect(sequenceBox()).toHaveAccessibleDescription(/enter a protein sequence/i)
    expect(substitutionsBox()).toHaveAccessibleDescription(/at least one substitution/i)
    // The selector can't be emptied: it still holds HUMAN.
    expect(speciesBox()).toBeValid()
    expect(bodies).toEqual([])
    expect(router.state.location.pathname).toBe('/csnp')
  })

  it.each([
    ['two sequences', sequenceBox, '>one\nMKV\n>two\nMKV', /more than one sequence/i],
    ['too many residues', sequenceBox, 'M'.repeat(50_001), /50,000 residues/],
    ['too many substitutions', substitutionsBox, 'L1P '.repeat(1_001), /1,000 substitutions/],
    ['a token that is too long', substitutionsBox, `L1P ${'L'.repeat(33)}`, /substitution 2 .*32/i],
    [
      'tokens that are not substitutions, naming them',
      substitutionsBox,
      'L46P XYZ\nC130R G12|',
      /substitutions 2 \(XYZ\), 4 \(G12\|\)/i,
    ],
    [
      'a semicolon, which does not separate substitutions',
      substitutionsBox,
      'L46P;C130R',
      /substitution 1 \(L46P;C130R\)/i,
    ],
  ])(
    'shows an error for %s, on its field only, and sends nothing',
    async (_name, box, text, error) => {
      const bodies = serveStart()
      const { user } = renderRoute('/csnp')
      await user.click(main().getByRole('button', { name: /use an example/i }))
      await user.clear(box())
      await user.click(box())
      await user.paste(text)

      await user.click(submitButton())

      expect(box()).toBeInvalid()
      expect(box()).toHaveAccessibleDescription(error)
      const others = [sequenceBox(), substitutionsBox(), speciesBox()].filter(b => b !== box())
      for (const other of others) expect(other).toBeValid()
      expect(bodies).toEqual([])
    }
  )

  it('clears a field’s error once it is edited', async () => {
    const { user } = renderRoute('/csnp')
    await user.click(submitButton())
    expect(sequenceBox()).toBeInvalid()

    await user.type(sequenceBox(), 'M')

    expect(sequenceBox()).toBeValid()
    expect(substitutionsBox()).toBeInvalid()
  })
})

describe('submitting a cSNP request', () => {
  it("sends the sequence as typed, the substitutions split, the chosen species' code, and opens the job", async () => {
    const bodies = serveStart()
    const { user, router } = renderRoute('/csnp')
    await fillValid(user)
    await chooseSpecies(user, 'plas', 'Plasmodium falciparum (PLAF7)')

    await user.click(submitButton())

    await waitFor(() => expect(router.state.location.pathname).toMatch(JOB_PATH))
    expect(bodies).toEqual([
      {
        service: 'csnp',
        input: { sequence: SEQUENCE, substitutions: ['L4P', 'c13r', 'G12V'], species: 'PLAF7' },
      },
    ])
    expect(await main().findByRole('status')).toHaveTextContent(/queued/i)
  })

  it('sends comma-separated substitutions as separate ones, and opens the job', async () => {
    const bodies = serveStart()
    const { user, router } = renderRoute('/csnp')
    await user.click(sequenceBox())
    await user.paste(SEQUENCE)
    await user.click(substitutionsBox())
    await user.paste('L4P,c13r')

    await user.click(submitButton())

    await waitFor(() => expect(router.state.location.pathname).toMatch(JOB_PATH))
    expect(bodies).toEqual([
      {
        service: 'csnp',
        input: { sequence: SEQUENCE, substitutions: ['L4P', 'c13r'], species: 'HUMAN' },
      },
    ])
  })

  it('is disabled while the request is in flight', async () => {
    let release = () => {}
    serveStart(undefined, new Promise<void>(resolve => (release = resolve)))
    const { user, router } = renderRoute('/csnp')
    await fillValid(user)

    await user.click(submitButton())

    await waitFor(() => expect(submitButton()).toBeDisabled())
    expect(router.state.location.pathname).toBe('/csnp')
    release()
    await waitFor(() => expect(router.state.location.pathname).toMatch(JOB_PATH))
  })
})

describe("the API's validation errors", () => {
  it("shows a 422's msg on the field its loc names, keeps the input, and stays", async () => {
    serveValidationProblem({
      loc: ['body', 'csnp', 'input', 'species'],
      msg: 'The API refuses this species.',
    })
    const { user, router } = renderRoute('/csnp')
    await fillValid(user)

    await user.click(submitButton())

    await waitFor(() => expect(speciesBox()).toBeInvalid())
    expect(speciesBox()).toHaveAccessibleDescription(/the api refuses this species/i)
    expect(sequenceBox()).toBeValid()
    expect(sequenceBox()).toHaveValue(SEQUENCE)
    expect(substitutionsBox()).toHaveValue('L4P c13r\nG12V')
    expect(speciesBox()).toHaveValue(HUMAN)
    expect(router.state.location.pathname).toBe('/csnp')
  })

  it("names the substitution a 422's error is about, counted from 1", async () => {
    serveValidationProblem({
      loc: ['body', 'csnp', 'input', 'substitutions', 2],
      msg: 'The API refuses this token.',
    })
    const { user } = renderRoute('/csnp')
    await fillValid(user)

    await user.click(submitButton())

    await waitFor(() => expect(substitutionsBox()).toBeInvalid())
    expect(substitutionsBox()).toHaveAccessibleDescription(
      /substitution 3 \(G12V\): the api refuses this token/i
    )
  })

  it('shows an error on no field of the form with the form', async () => {
    serveValidationProblem({ loc: ['body', 'csnp', 'input', 'organism'], msg: 'Extra inputs.' })
    const { user } = renderRoute('/csnp')
    await fillValid(user)

    await user.click(submitButton())

    expect(await main().findByRole('alert')).toHaveTextContent(/extra inputs/i)
    for (const box of [sequenceBox(), substitutionsBox(), speciesBox()]) {
      expect(box).toBeValid()
    }
  })

  it("clears the API's error when the field is edited, and opens the job once accepted", async () => {
    serveValidationProblem({ loc: ['body', 'csnp', 'input', 'species'], msg: 'Refused.' })
    const { user, router } = renderRoute('/csnp')
    await fillValid(user)
    await user.click(submitButton())
    await waitFor(() => expect(speciesBox()).toBeInvalid())

    await chooseSpecies(user, 'RAT', 'Rattus norvegicus (RAT)')

    expect(speciesBox()).toBeValid()
    serveStart()
    await user.click(submitButton())
    await waitFor(() => expect(router.state.location.pathname).toMatch(JOB_PATH))
  })
})

describe('when the job is not started', () => {
  it('treats a 501 as any other failure to start, keeps the input, and stays', async () => {
    // The API no longer answers 501 for a csnp request: nothing special is shown for one.
    const bodies = serveProblem(501, {
      type: 'about:blank',
      title: 'Not Implemented',
      status: 501,
      detail: 'Not implemented.',
    })
    const { user, router } = renderRoute('/csnp')
    await fillValid(user)

    await user.click(submitButton())

    const alert = await main().findByRole('alert')
    expect(alert).toHaveTextContent(/couldn.t be started/i)
    expect(bodies).toHaveLength(1)
    expect(sequenceBox()).toHaveValue(SEQUENCE)
    expect(substitutionsBox()).toHaveValue('L4P c13r\nG12V')
    expect(speciesBox()).toHaveValue(HUMAN)
    expect(router.state.location.pathname).toBe('/csnp')
    expect(screen.getByRole('main').textContent).not.toMatch(/501|not implemented/i)
    expect(submitButton()).toBeEnabled()

    serveStart()
    await user.click(submitButton())
    await waitFor(() => expect(router.state.location.pathname).toMatch(JOB_PATH))
  })

  it('says the job could not be started on a 500, with no status or build details', async () => {
    serveProblem(500, {
      type: 'about:blank',
      title: 'Internal Server Error',
      status: 500,
      detail: 'at /opt/app',
    })
    const { user, router } = renderRoute('/csnp')
    await fillValid(user)

    await user.click(submitButton())

    const alert = await main().findByRole('alert')
    expect(alert).toHaveTextContent(/couldn.t be started/i)
    expect(screen.getByRole('main').textContent).not.toMatch(BUILD_DETAILS)
    expect(screen.getByRole('main').textContent).not.toMatch(/500|internal server error/i)
    expect(router.state.location.pathname).toBe('/csnp')
    expect(submitButton()).toBeEnabled()

    serveStart()
    await user.click(submitButton())
    await waitFor(() => expect(router.state.location.pathname).toMatch(JOB_PATH))
  })

  it.each([
    ['the network fails', () => HttpResponse.error()],
    [
      'the dev proxy has no API behind it',
      () => new HttpResponse(null, { status: 500, headers: { 'Content-Type': 'text/plain' } }),
    ],
    [
      'a server in between answers 503',
      () =>
        new HttpResponse('<html>Service Unavailable</html>', {
          status: 503,
          headers: { 'Content-Type': 'text/html' },
        }),
    ],
  ])(
    "says the scoring service can't be reached when %s, and keeps the input",
    async (_, answer) => {
      server.use(http.post('/api/v1/jobs', answer))
      const { user, router } = renderRoute('/csnp')
      await fillValid(user)

      await user.click(submitButton())

      const alert = await main().findByRole('alert')
      expect(alert).toHaveTextContent(/can.t be reached/i)
      expect(alert).not.toHaveTextContent(/couldn.t be started/i)
      expect(screen.getByRole('main').textContent).not.toMatch(BUILD_DETAILS)
      expect(screen.getByRole('main').textContent).not.toMatch(/500|503|unavailable/i)
      expect(router.state.location.pathname).toBe('/csnp')
      expect(sequenceBox()).not.toHaveValue('')
      expect(submitButton()).toBeEnabled()
    }
  )

  it('treats a 422 without field errors as a failure to start', async () => {
    serveProblem(422, { type: 'about:blank', title: 'x', status: 422, detail: 'x' })
    const { user } = renderRoute('/csnp')
    await fillValid(user)

    await user.click(submitButton())

    expect(await main().findByRole('alert')).toHaveTextContent(/couldn.t be started/i)
  })
})

describe('the species selector', () => {
  it('offers each species the API lists, by name and code, sorted by name', async () => {
    const { user } = renderRoute('/csnp')
    await speciesLoaded()

    await user.click(speciesBox())

    const names = (await screen.findAllByRole('option')).map(option => option.textContent)
    const expected = mockedSpecies
      .map(({ code, name }) => `${name} (${code})`)
      .sort((a, b) => a.localeCompare(b, 'en'))
    expect(names).toEqual(expected)
  })

  it('finds a species by part of its name, in any case', async () => {
    const { user } = renderRoute('/csnp')

    await search(user, 'MUSCUL')

    const options = await screen.findAllByRole('option')
    expect(options.map(option => option.textContent)).toEqual(['Mus musculus (MOUSE)'])
    await user.click(options[0]!)
    expect(speciesBox()).toHaveValue('Mus musculus (MOUSE)')
  })

  it('finds a species by its code, in any case', async () => {
    const { user } = renderRoute('/csnp')

    await search(user, 'plaf7')

    const options = await screen.findAllByRole('option')
    expect(options.map(option => option.textContent)).toEqual(['Plasmodium falciparum (PLAF7)'])
  })

  it('says when no species matches, and keeps the species chosen before', async () => {
    const { user } = renderRoute('/csnp')

    await search(user, 'xyz')

    expect(screen.queryAllByRole('option')).toEqual([])
    expect(main().getByText(/no species matches/i)).toBeInTheDocument()
    await user.click(sequenceBox())
    expect(speciesBox()).toHaveValue(HUMAN)
  })

  it('works with the keyboard alone, and sends the code', async () => {
    const bodies = serveStart()
    const { user, router } = renderRoute('/csnp')
    await fillValid(user)
    await speciesLoaded()

    await user.tab()
    expect(speciesBox()).toHaveFocus()
    await user.keyboard('rattus')
    await user.keyboard('{ArrowDown}{Enter}')
    expect(speciesBox()).toHaveValue('Rattus norvegicus (RAT)')
    await user.click(submitButton())

    await waitFor(() => expect(router.state.location.pathname).toMatch(JOB_PATH))
    expect(bodies).toEqual([
      expect.objectContaining({ input: expect.objectContaining({ species: 'RAT' }) }),
    ])
  })

  it('says the species are loading until the list arrives, and the form can be filled', async () => {
    let release = () => {}
    const gate = new Promise<void>(resolve => (release = resolve))
    server.use(
      http.get('/api/v1/csnp/species', async () => {
        await gate
        return HttpResponse.json(mockedSpecies)
      })
    )
    const { user } = renderRoute('/csnp')

    expect(speciesBox()).toBeDisabled()
    expect(speciesBox()).toHaveAttribute('placeholder', expect.stringMatching(/loading/i))
    await fillValid(user)
    expect(substitutionsBox()).toHaveValue('L4P c13r\nG12V')

    release()
    await speciesLoaded()
    expect(speciesBox()).toBeEnabled()
  })
})

describe('when the species list can’t be loaded', () => {
  function serveSpeciesFailure() {
    server.use(
      http.get('/api/v1/csnp/species', () =>
        HttpResponse.json(
          { type: 'about:blank', title: 'x', status: 500, detail: 'at /opt/app :8000' },
          { status: 500, headers: PROBLEM }
        )
      )
    )
  }

  function retryButton() {
    return main().getByRole('button', { name: /load the list of species again/i })
  }

  async function fallbackShown() {
    expect(await main().findByRole('button', { name: /species again/i })).toBeInTheDocument()
  }

  it('offers a box for the code, holding HUMAN, says why in fixed text, and offers to retry', async () => {
    serveSpeciesFailure()
    renderRoute('/csnp')

    await fallbackShown()

    expect(speciesBox()).toHaveValue('HUMAN')
    expect(speciesBox()).toBeEnabled()
    expect(speciesBox()).toHaveAccessibleDescription(/couldn.t be loaded/i)
    expect(screen.getByRole('main').textContent).not.toMatch(BUILD_DETAILS)
    expect(screen.getByRole('main').textContent).not.toMatch(/500/)
  })

  it('sends a typed code, trimmed', async () => {
    serveSpeciesFailure()
    const bodies = serveStart()
    const { user, router } = renderRoute('/csnp')
    await fallbackShown()
    await fillValid(user)
    await user.clear(speciesBox())
    await user.type(speciesBox(), 'MOUSE ')

    await user.click(submitButton())

    await waitFor(() => expect(router.state.location.pathname).toMatch(JOB_PATH))
    expect(bodies).toEqual([
      expect.objectContaining({ input: expect.objectContaining({ species: 'MOUSE' }) }),
    ])
  })

  it.each([
    ['empty', '', /species code/i],
    ['lower case', 'human', /upper-case/i],
    ['too long', 'HOMOSAPIENS', /upper-case/i],
  ])(
    'checks the shape of a typed code: %s is refused on its field only',
    async (_name, text, error) => {
      serveSpeciesFailure()
      const bodies = serveStart()
      const { user } = renderRoute('/csnp')
      await fallbackShown()
      await fillValid(user)
      await user.clear(speciesBox())
      if (text) await user.type(speciesBox(), text)

      await user.click(submitButton())

      expect(speciesBox()).toBeInvalid()
      expect(speciesBox()).toHaveAccessibleDescription(error)
      expect(sequenceBox()).toBeValid()
      expect(substitutionsBox()).toBeValid()
      expect(bodies).toEqual([])
    }
  )

  it('brings the selector back on a retry, keeping the typed species', async () => {
    serveSpeciesFailure()
    const { user } = renderRoute('/csnp')
    await fallbackShown()
    await user.clear(speciesBox())
    await user.type(speciesBox(), 'MOUSE')
    server.resetHandlers()

    await user.click(retryButton())

    await waitFor(() => expect(speciesBox()).toHaveValue('Mus musculus (MOUSE)'))
    expect(main().queryByRole('button', { name: /species again/i })).toBeNull()
  })

  it('refuses a typed code the list turns out not to have, and sends nothing', async () => {
    serveSpeciesFailure()
    const { user } = renderRoute('/csnp')
    await fallbackShown()
    await fillValid(user)
    await user.clear(speciesBox())
    await user.type(speciesBox(), 'ZZZZZ')
    server.resetHandlers()
    const bodies = serveStart()
    await user.click(retryButton())
    await waitFor(() => expect(main().queryByRole('button', { name: /species again/i })).toBeNull())

    await user.click(submitButton())

    expect(speciesBox()).toBeInvalid()
    expect(speciesBox()).toHaveAccessibleDescription(/from the list/i)
    // The code itself, not a blank, so the user sees what the message is about.
    expect(speciesBox()).toHaveValue('ZZZZZ')
    expect(bodies).toEqual([])
  })
})

describe('after submitting', () => {
  // Submits a valid input with the species PLAF7, and waits for the job's page.
  async function submitted() {
    const bodies = serveStart()
    const rendered = renderRoute('/csnp')
    await fillValid(rendered.user)
    await chooseSpecies(rendered.user, 'plas', 'Plasmodium falciparum (PLAF7)')
    await rendered.user.click(submitButton())
    expect(await main().findByRole('status')).toHaveTextContent(/queued/i)
    return { ...rendered, bodies }
  }

  it('reopens the form filled in as typed from "Edit and resubmit", and says so', async () => {
    const { user, router } = await submitted()

    await user.click(main().getByRole('link', { name: /edit and resubmit/i }))

    expect(router.state.location.pathname).toBe('/csnp')
    expect(main().getByText(/filled in from your earlier job/i)).toBeInTheDocument()
    expect(sequenceBox()).toHaveValue(SEQUENCE)
    expect(substitutionsBox()).toHaveValue('L4P c13r\nG12V')
    await waitFor(() => expect(speciesBox()).toHaveValue('Plasmodium falciparum (PLAF7)'))
  })

  it('starts a new job from the edited input', async () => {
    const { user, router, bodies } = await submitted()
    const first = router.state.location.pathname

    await user.click(main().getByRole('link', { name: /edit and resubmit/i }))
    await user.clear(substitutionsBox())
    await user.type(substitutionsBox(), 'K9A')
    await user.click(submitButton())

    await waitFor(() => expect(router.state.location.pathname).toMatch(JOB_PATH))
    expect(router.state.location.pathname).not.toBe(first)
    expect(bodies).toHaveLength(2)
    expect(bodies[1]).toEqual({
      service: 'csnp',
      input: { sequence: SEQUENCE, substitutions: ['K9A'], species: 'PLAF7' },
    })
  })

  it('starts an empty form, without the note, from the cSNP tab on an edited form', async () => {
    const { user, router } = await submitted()
    await user.click(main().getByRole('link', { name: /edit and resubmit/i }))
    expect(main().getByText(/filled in from your earlier job/i)).toBeInTheDocument()

    await user.click(
      within(screen.getByRole('navigation', { name: /services/i })).getByRole('link', {
        name: /csnp scoring/i,
      })
    )

    expect(router.state.location.pathname).toBe('/csnp')
    expect(main().queryByText(/filled in from your earlier job/i)).not.toBeInTheDocument()
    expect(sequenceBox()).toHaveValue('')
    expect(substitutionsBox()).toHaveValue('')
  })

  it('drops the note when the example replaces the edited input', async () => {
    const { user } = await submitted()
    await user.click(main().getByRole('link', { name: /edit and resubmit/i }))

    await user.click(main().getByRole('button', { name: /use an example/i }))

    expect(main().queryByText(/filled in from your earlier job/i)).not.toBeInTheDocument()
    expect(sequenceBox()).not.toHaveValue(SEQUENCE)
  })

  it('opens an empty form from "New cSNP search"', async () => {
    const { user, router } = await submitted()

    await user.click(main().getByRole('link', { name: /new csnp search/i }))

    expect(router.state.location.pathname).toBe('/csnp')
    expect(sequenceBox()).toHaveValue('')
    expect(substitutionsBox()).toHaveValue('')
    expect(main().queryByText(/filled in from your earlier job/i)).not.toBeInTheDocument()
  })
})

// Leaving while a job starts. Under StrictMode, as main.tsx renders the app, since the hook that
// decides whether to open the job keeps where the page is in an effect.
describe('leaving the cSNP form while the job starts', () => {
  function tab(name: RegExp) {
    return within(screen.getByRole('navigation', { name: /services/i })).getByRole('link', { name })
  }

  function hold() {
    let release = () => {}
    const gate = new Promise<void>(resolve => {
      release = resolve
    })
    return { gate, release: () => release() }
  }

  it('stays where the user went, and still keeps the input', async () => {
    const { gate, release } = hold()
    serveStart(undefined, gate)
    const { user, router, store } = renderRoute('/csnp', { strict: true })
    await fillValid(user)
    await user.click(submitButton())
    await waitFor(() => expect(submitButton()).toBeDisabled())

    await user.click(tab(/id mapping/i))
    expect(router.state.location.pathname).toBe('/refmap')
    release()

    const [id] = await startedJobs(store)
    expect(router.state.location.pathname).toBe('/refmap')

    // The input is kept all the same, so the job's page offers to edit it.
    await act(() => router.navigate(`/jobs/${id}`))
    expect(await main().findByRole('link', { name: /edit and resubmit/i })).toBeInTheDocument()
  })

  it("stays on a fresh form after following the form's own tab", async () => {
    const { gate, release } = hold()
    serveStart(undefined, gate)
    const { user, router, store } = renderRoute('/csnp', { strict: true })
    await fillValid(user)
    await user.click(submitButton())
    await waitFor(() => expect(submitButton()).toBeDisabled())

    await user.click(tab(/csnp scoring/i))
    release()

    expect(await startedJobs(store)).toHaveLength(1)
    expect(router.state.location.pathname).toBe('/csnp')
    expect(submitButton()).toBeEnabled()
  })

  it('opens the job when the user stays', async () => {
    const { gate, release } = hold()
    serveStart(undefined, gate)
    const { user, router, store } = renderRoute('/csnp', { strict: true })
    await fillValid(user)
    await user.click(submitButton())
    await waitFor(() => expect(submitButton()).toBeDisabled())
    release()

    const [id] = await startedJobs(store)
    expect(router.state.location.pathname).toBe(`/jobs/${id}`)
  })
})
