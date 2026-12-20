/** Page background: --bg-base with four large blurred pastel blobs and a faint film grain. */
export function Backdrop() {
  return (
    <>
      <div className="app-backdrop" aria-hidden="true">
        <span
          className="blob"
          style={{
            left: '-14vw',
            bottom: '-22vh',
            width: '58vw',
            height: '62vh',
            background: 'var(--bg-blob-peach)',
            opacity: 0.85,
          }}
        />
        <span
          className="blob"
          style={{
            left: '30vw',
            top: '38vh',
            width: '44vw',
            height: '52vh',
            background: 'var(--bg-blob-pink)',
            opacity: 0.55,
          }}
        />
        <span
          className="blob"
          style={{
            right: '-12vw',
            bottom: '-18vh',
            width: '52vw',
            height: '64vh',
            background: 'var(--bg-blob-lav)',
            opacity: 0.8,
          }}
        />
        <span
          className="blob"
          style={{
            right: '8vw',
            top: '-24vh',
            width: '36vw',
            height: '44vh',
            background: 'var(--bg-blob-peach)',
            opacity: 0.45,
          }}
        />
      </div>
      <div className="film-grain" aria-hidden="true" />
    </>
  );
}
