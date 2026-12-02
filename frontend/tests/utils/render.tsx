import { MantineProvider } from '@mantine/core'
import { render } from '@testing-library/react'
import { StrictMode } from 'react'
import { userEvent } from '@testing-library/user-event'
import { Provider } from 'react-redux'
// RouterProvider from 'react-router', not 'react-router/dom' as in main.tsx:
// under Vitest, 'react-router/dom' loads React Router's CommonJS build, whose
// contexts differ from the ESM build that <Outlet> and <Link> use, so nested
// routes render empty. The /dom version only adds flushSync, which tests don't use.
import { createMemoryRouter, RouterProvider, type RouteObject } from 'react-router'

import { routes as appRoutes } from '@/app/router'
import { makeStore } from '@/app/store'
import { cssVariablesResolver, theme } from '@/app/theme'

type Options = {
  /** Defaults to the app's own route table. */
  routes?: RouteObject[]
  /** The base path, as main.tsx passes it; `path` then starts with it. */
  basename?: string
  /**
   * Wraps the app in StrictMode, as main.tsx does, so effects run, clean up and run again on
   * mount. Off by default, as the tests were written without it.
   */
  strict?: boolean
}

// Renders a URL with the same providers as main.tsx: a fresh store, the theme
// and a memory router.
export function renderRoute(
  path: string,
  { routes = appRoutes, basename, strict = false }: Options = {}
) {
  const store = makeStore()
  const router = createMemoryRouter(routes, { initialEntries: [path], basename })
  const user = userEvent.setup()
  const app = (
    <Provider store={store}>
      {/* env="test": no transitions or portals, and a Select's dropdown isn't hidden for
          having no layout, which jsdom never has. */}
      <MantineProvider theme={theme} cssVariablesResolver={cssVariablesResolver} env="test">
        <RouterProvider router={router} />
      </MantineProvider>
    </Provider>
  )
  const result = render(strict ? <StrictMode>{app}</StrictMode> : app)
  return { ...result, store, router, user }
}
