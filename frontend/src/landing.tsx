// The public page. It uses no browser API while rendering, so the build can pre-render it (prerender.tsx).
import { Arena } from "./arena";
import { Mark } from "./mark";

export function SkipToContent() {
  return (
    <a className="skip" href="#main-content" onClick={(event) => {
      const main = document.getElementById("main-content");
      if (main) {
        event.preventDefault();
        main.focus();
      }
    }}>
      Skip to content
    </a>
  );
}

export function Landing({ sourceUrl }: { sourceUrl: string | null }) {
  const toTop = () => window.scrollTo(0, 0);
  return (
    <>
      <header className="public-nav">
        <a className="wordmark" href="#">
          <Mark />
          BATTLE IT OUT<span className="event-label">INNOFEST</span>
        </a>
        <nav aria-label="Main navigation">
          <a href="#how">How it works</a>
          <a href="#rules">The rules</a>
          <a href="#console" onClick={toTop} className="small-button">
            Competition console
          </a>
        </nav>
      </header>
      <main id="main-content" tabIndex={-1}>
        <section className="hero">
          <div className="hero-copy">
            <p className="eyebrow">
              <span className="line" /> CODE. COMPETE. ADAPT.
            </p>
            <h1>
              YOUR CODE.
              <br />
              YOUR STRATEGY.
              <br />
              <em>THEIR PROBLEM.</em>
            </h1>
            <p className="lede">
              Build a Python bot. Send it into the arena. Let your strategy do
              the talking.
            </p>
            <div className="hero-actions">
              <a href="#console" onClick={toTop} className="primary">
                Enter the competition console
              </a>
              <a href="#how">Explore the format</a>
            </div>
            <p className="hero-foot">
              An INNOFEST programming competition
              <br />
              Powered by the existing Battlecode 2026 engine.
            </p>
          </div>
          <div className="arena-frame">
            <div className="arena-toolbar">
              <span>THE STRATEGY LAB</span>
              <span className="tag">ILLUSTRATION</span>
            </div>
            <Arena demo />
            <div className="arena-footer">
              <span>
                <i className="legend a" /> YOUR STRATEGY
              </span>
              <span>
                <i className="legend b" /> THE OPPOSITION
              </span>
            </div>
            <p className="caption">
              Illustrated arena. Real matches are visible to signed-in
              tournament members.
            </p>
            <div className="floating-note">
              <code>def turn():</code>
              <span>Make your next move.</span>
            </div>
          </div>
        </section>
        <ul className="format-strip" aria-label="Competition format">
          <li>PYTHON BOTS</li>
          <li className="separator" aria-hidden="true">×</li>
          <li>SINGLE ELIMINATION</li>
          <li className="separator" aria-hidden="true">×</li>
          <li>ONE SHARED RULE SET</li>
          <li className="separator" aria-hidden="true">×</li>
          <li>REAL ENGINE. REAL RESULTS.</li>
        </ul>
        <section className="how-section" id="how">
          <div className="section-heading">
            <p className="eyebrow">FROM IDEA TO ARENA</p>
            <h2>
              A little code.
              <br />A lot of possibility.
            </h2>
            <p>
              Start with your tournament invitation. Bring a strategy worth
              testing.
            </p>
          </div>
          <ol className="steps">
            <li><article>
              <span className="step-icon">{"{ }"}</span>
              <h3>Build your bot</h3>
              <p>
                Use Python and a <code>turn()</code> entry point. Submit{" "}
                <code>bot.py</code> on its own, or a flat bundle with helper
                modules and curated dependencies.
              </p>
            </article></li>
            <li><article>
              <span className="step-icon">✓</span>
              <h3>Put it to the test</h3>
              <p>
                Every upload is validated and plays trial games. Your latest
                valid version becomes active. An invalid replacement keeps your
                previous bot in play.
              </p>
            </article></li>
            <li><article>
              <span className="step-icon">⚑</span>
              <h3>Let strategy decide</h3>
              <p>
                The Organizer starts each round. Watch your match, study the
                results, and follow the bracket as winners advance.
              </p>
            </article></li>
          </ol>
        </section>
        <section className="rules-section" id="rules">
          <div>
            <p className="eyebrow">KNOW THE PLAYING FIELD</p>
            <h2>
              Clear rules.
              <br />
              Room for clever code.
            </h2>
            <a href="#console" onClick={toTop} className="primary">
              Open your tournament
            </a>
          </div>
          <dl>
            <div>
              <dt>Invitation-only entry</dt>
              <dd>
                Register through your official tournament invitation. Your team
                and role come from the roster.
              </dd>
            </div>
            <div>
              <dt>One environment for everyone</dt>
              <dd>
                Platform-wide execution limits apply. Dependencies come from the
                published curated catalogue; participant package installation is
                unavailable.
              </dd>
            </div>
            <div>
              <dt>Every outcome has a record</dt>
              <dd>
                Tie-break maps resolve ties before a stored digital coin flip.
                Results, analytics and disputes make the outcome reviewable.
              </dd>
            </div>
            <div>
              <dt>Your source stays with your team</dt>
              <dd>
                Other teams cannot see your bot. Tournament members can watch
                private live boards; replays are removed when the tournament is
                archived.
              </dd>
            </div>
          </dl>
        </section>
        <section className="closing">
          <p className="eyebrow">THE NEXT MOVE IS YOURS</p>
          <h2>Bring a better strategy.</h2>
          <p>
            Register with your invitation code, or sign in. Contact your
            Organizer if you need an invitation or account help.
          </p>
          <div className="closing-actions">
            <a className="primary" href="/login">Sign in</a>
            <a href="/register">Register with an invitation</a>
          </div>
        </section>
      </main>
      <footer className="public-footer">
        <a href="#" className="wordmark">
          <Mark />
          BATTLE IT OUT
        </a>
        <span>
          INNOFEST · Built on Battlecode 2026
          <br />
          An independent competition; no affiliation or endorsement implied.
          {sourceUrl && <><br /><a href={sourceUrl}>Source code (AGPL-3.0)</a></>}
        </span>
      </footer>
    </>
  );
}
