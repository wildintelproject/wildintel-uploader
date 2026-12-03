import '@testing-library/jest-dom/vitest'
import { afterEach } from 'vitest'
import '../i18n'
import { cleanup, configure } from '@testing-library/react'

// What a test waits for (findBy…, waitFor) before it fails: 5 s, not the 1 s of the library. The first test of a file is slow to render, and on a busy machine
// (or a slow CI one) a table that appears a moment later made the tests fail now and then, with nothing wrong in them.
configure({ asyncUtilTimeout: 5000 })

afterEach(cleanup)
