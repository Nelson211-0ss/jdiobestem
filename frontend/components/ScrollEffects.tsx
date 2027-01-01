'use client';

import { usePathname } from 'next/navigation';
import { useEffect } from 'react';

const REVEAL_CLASSES = ['sr-fade-up', 'sr-fade-left', 'sr-fade-right', 'sr-zoom'];
const REVEAL_SELECTOR = REVEAL_CLASSES.map((c) => `.${c}`).join(', ');
// Matches the 0.65s transition in scroll-animations.css, plus a little slack.
const REVEAL_MS = 750;
const STAGGER_MS = 70;
const MAX_STAGGER_STEPS = 5;

/**
 * Marks the blocks of every page section for a scroll reveal, so pages do not
 * have to be annotated by hand (and stay animated as their markup changes).
 *
 * For each top-level `<section>` in `<main>`, it walks down through single-child
 * wrappers (section > .container-page > grid, …) to the box that holds the
 * section's content, and reveals that box's children one by one. A child that
 * is itself a grid of cards reveals its cards instead, staggered.
 *
 * Only elements still below the fold are touched. Anything already on screen
 * when the page loads is left exactly as rendered, so there is no flash of
 * content disappearing and coming back, and the page reads fine without JS.
 *
 * Opt a block out with `data-no-reveal`. Sections that already use `sr-*`
 * classes by hand (About, Impact, Contact, the country pages) are skipped.
 */
function collectAutoTargets(): { el: HTMLElement; delay: number }[] {
  const main = document.querySelector('main');
  if (!main) return [];

  const sections = Array.from(main.querySelectorAll<HTMLElement>('section')).filter(
    (s) =>
      !s.parentElement?.closest('section') &&
      !s.closest('[data-no-reveal]') &&
      // A section someone has already choreographed by hand keeps their version.
      !s.querySelector(REVEAL_SELECTOR)
  );

  const fold = window.innerHeight;
  const isCandidate = (el: Element): el is HTMLElement => {
    if (!(el instanceof HTMLElement)) return false;
    if (el.hasAttribute('data-no-reveal') || el.matches(REVEAL_SELECTOR)) return false;
    if (el.getAttribute('aria-hidden') === 'true') return false;
    const style = getComputedStyle(el);
    // Decorative layers and hidden bits: nothing to reveal.
    if (style.position === 'absolute' || style.position === 'fixed' || style.display === 'none') {
      return false;
    }
    return el.getBoundingClientRect().top > fold;
  };

  const targets: { el: HTMLElement; delay: number }[] = [];
  for (const section of sections) {
    let box: Element = section;
    for (let i = 0; i < 4 && box.children.length === 1; i++) box = box.children[0];

    for (const child of Array.from(box.children)) {
      const display = getComputedStyle(child).display;
      const cards = Array.from(child.children);
      const isCardGrid =
        (display === 'grid' || display === 'inline-grid') && cards.length >= 2 && cards.length <= 12;

      if (isCardGrid) {
        cards.forEach((card, i) => {
          if (isCandidate(card)) {
            targets.push({ el: card, delay: Math.min(i, MAX_STAGGER_STEPS) * STAGGER_MS });
          }
        });
      } else if (isCandidate(child)) {
        targets.push({ el: child, delay: 0 });
      }
    }
  }
  return targets;
}

/**
 * Viewport-triggered page effects, ported from the old main.js.
 *
 *  - `.sr-fade-up` / `.sr-fade-left` / `.sr-fade-right` / `.sr-zoom` reveal once
 *    they scroll into view (class `sr-in`). Section content is marked for this
 *    automatically, see `collectAutoTargets`.
 *  - `.counter[data-target]` counts up the first time it is seen.
 *
 * Both respect `prefers-reduced-motion` by jumping straight to the end state.
 * Re-runs on navigation because App Router transitions swap page content without
 * a document load.
 */
export default function ScrollEffects() {
  const pathname = usePathname();

  useEffect(() => {
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const observers: IntersectionObserver[] = [];
    const timers = new Set<number>();

    // --- Automatic section reveals -------------------------------------------
    // Skipped entirely under reduced motion: nothing is hidden in the first place.
    // Auto-marked elements get their `sr-*` classes and delay removed once the
    // reveal has played, so the element's own transitions (card hovers and the
    // like) are not overridden afterwards.
    if (!reduceMotion) {
      for (const { el, delay } of collectAutoTargets()) {
        el.classList.add('sr-fade-up');
        el.dataset.srAuto = '';
        if (delay) el.style.transitionDelay = `${delay}ms`;
      }
    }

    const settleAuto = (el: Element) => {
      if (!(el instanceof HTMLElement) || !('srAuto' in el.dataset)) return;
      const delay = parseInt(el.style.transitionDelay, 10) || 0;
      const id = window.setTimeout(() => {
        timers.delete(id);
        // Drop the transition first so removing the classes cannot animate.
        el.style.transition = 'none';
        el.classList.remove('sr-fade-up', 'sr-in');
        el.style.transitionDelay = '';
        delete el.dataset.srAuto;
        void el.offsetWidth;
        el.style.transition = '';
      }, REVEAL_MS + delay);
      timers.add(id);
    };

    // --- Scroll reveal -----------------------------------------------------
    const revealTargets = document.querySelectorAll<HTMLElement>(REVEAL_SELECTOR);
    if (revealTargets.length) {
      if (reduceMotion) {
        revealTargets.forEach((el) => el.classList.add('sr-in'));
      } else {
        const revealObserver = new IntersectionObserver(
          (entries) => {
            entries.forEach((entry) => {
              // Also reveal anything already scrolled past (an anchor jump or a
              // fast fling can skip right over it), so scrolling back up never
              // shows an empty band waiting to fade in.
              if (!entry.isIntersecting && entry.boundingClientRect.top > 0) return;
              entry.target.classList.add('sr-in');
              revealObserver.unobserve(entry.target);
              settleAuto(entry.target);
            });
          },
          { rootMargin: '0px 0px -10% 0px', threshold: 0.08 }
        );
        revealTargets.forEach((el) => revealObserver.observe(el));
        observers.push(revealObserver);
      }
    }

    // --- Impact counters ---------------------------------------------------
    const counters = document.querySelectorAll<HTMLElement>('.counter');
    const frames = new Set<number>();

    const finalValue = (el: HTMLElement) => {
      const target = parseInt(el.getAttribute('data-target') ?? '', 10);
      if (Number.isNaN(target)) return;
      const prefix = el.getAttribute('data-prefix') ?? '';
      const suffix = el.getAttribute('data-suffix') ?? '';
      el.textContent = prefix + target.toLocaleString() + suffix;
    };

    const animate = (el: HTMLElement, target: number, duration = 1400) => {
      const prefix = el.getAttribute('data-prefix') ?? '';
      const suffix = el.getAttribute('data-suffix') ?? '';
      const increment = target / (duration / 16);
      let value = 0;
      el.textContent = `${prefix}0${suffix}`;
      const step = () => {
        value += increment;
        if (value < target) {
          el.textContent = prefix + Math.floor(value).toLocaleString() + suffix;
          frames.add(requestAnimationFrame(step));
        } else {
          el.textContent = prefix + target.toLocaleString() + suffix;
        }
      };
      frames.add(requestAnimationFrame(step));
    };

    if (counters.length) {
      if (reduceMotion) {
        counters.forEach(finalValue);
      } else {
        // Each counter animates independently the moment it scrolls into view.
        const counterObserver = new IntersectionObserver(
          (entries) => {
            entries.forEach((entry) => {
              if (!entry.isIntersecting) return;
              const el = entry.target as HTMLElement;
              const target = parseInt(el.getAttribute('data-target') ?? '', 10);
              if (!Number.isNaN(target)) animate(el, target);
              counterObserver.unobserve(el);
            });
          },
          { threshold: 0.4, rootMargin: '0px 0px -10% 0px' }
        );
        counters.forEach((el) => counterObserver.observe(el));
        observers.push(counterObserver);
      }
    }

    return () => {
      observers.forEach((o) => o.disconnect());
      frames.forEach((id) => cancelAnimationFrame(id));
      timers.forEach((id) => clearTimeout(id));
    };
  }, [pathname]);

  return null;
}
