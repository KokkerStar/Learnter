import { describe, expect, it } from 'vitest';
import { parseRoute, routeHref } from './navigation.ts';

describe('navigation', () => {
  it('T23-N1: parses empty, root, encoded subject, unknown, and malformed hashes', () => {
    expect(parseRoute('')).toEqual({ view: 'home' });
    expect(parseRoute('#/')).toEqual({ view: 'home' });
    expect(parseRoute('#/przedmiot/a%20b')).toEqual({ view: 'subject', subjectId: 'a b' });
    expect(parseRoute('#/inne')).toEqual({ view: 'home' });
    expect(parseRoute('#/przedmiot/')).toEqual({ view: 'home' });
    expect(parseRoute('#/przedmiot/%E0%A4%A')).toEqual({ view: 'home' });
  });

  it('T23-N2: builds hrefs for home and subject routes', () => {
    expect(routeHref({ view: 'home' })).toBe('#/');
    expect(routeHref({ view: 'subject', subjectId: 'a b' })).toBe('#/przedmiot/a%20b');
  });

  it('T29-N1: parses and builds the notes route and rejects malformed ones', () => {
    const route = { view: 'notes', subjectId: 'a/b c' } as const;
    expect(routeHref(route)).toBe('#/przedmiot/a%2Fb%20c/notatki');
    expect(parseRoute(routeHref(route))).toEqual(route);
    expect(parseRoute('#/przedmiot//notatki')).toEqual({ view: 'home' });
    expect(parseRoute('#/przedmiot/a/inne')).toEqual({ view: 'home' });
    expect(parseRoute('#/przedmiot/%E0%A4%A/notatki')).toEqual({ view: 'home' });
  });
});
