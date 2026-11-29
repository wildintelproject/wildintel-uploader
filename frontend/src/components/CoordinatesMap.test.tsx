import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import CoordinatesMap from './CoordinatesMap'
import type { MapPoint } from './CoordinatesMap'

const point = (key: string, latitude: number, longitude: number): MapPoint => ({
  key, label: key, latitude, longitude, legend: 'deployed', fill: 'fill-amber-500', lines: [['State', 'Deployed']],
})
const POINTS = [point('DONA_0040', 37.13, -6.45), point('DONA_0018', 37.12, -6.44)]

describe('CoordinatesMap', () => {
  it('keeps the card of the point chosen, and lets no other be chosen until it is closed', async () => {
    render(<CoordinatesMap name="Map of the sites" points={POINTS} legend={[{ key: 'deployed', label: 'Deployed', dot: 'bg-amber-500' }]} />)

    await userEvent.click(screen.getByRole('button', { name: /^DONA_0040: .*Choose it$/ }))
    expect(screen.getByRole('region', { name: 'Details of DONA_0040' })).toBeInTheDocument()

    // pointing at another, or clicking it, changes nothing: the card stays
    const other = screen.getByRole('button', { name: /^DONA_0018: .*Close the details of the one chosen to choose it$/ })
    expect(other).toHaveAttribute('aria-disabled', 'true')
    await userEvent.hover(other)
    await userEvent.click(other)
    expect(screen.getByRole('region', { name: 'Details of DONA_0040' })).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Details of DONA_0018' })).not.toBeInTheDocument()

    // closed, another can be chosen
    await userEvent.click(within(screen.getByRole('region', { name: 'Details of DONA_0040' })).getByRole('button', { name: 'Close the details' }))
    await userEvent.click(screen.getByRole('button', { name: /^DONA_0018: .*Choose it$/ }))
    expect(screen.getByRole('region', { name: 'Details of DONA_0018' })).toBeInTheDocument()
  })
})
