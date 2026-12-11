import { frameUrl } from "../api.js";
import Icon from "./Icons.jsx";

/** The first screen: paste a link, or pick one of your saved templates. */
export default function Welcome({ link, newName, setLink, setNewName, onCreate, busy, saved, onPick, onDelete }) {
  return (
    <div className="welcome">
      <section className="hero">
        <p className="eyebrow">Reel Studio</p>
        <h1>Turn any reel into your template</h1>
        <p className="lead">Paste a public Instagram reel. We find its cuts, titles and sound, then you drop in your
          own photos and videos and finish the edit right here.</p>
        <form className="paste" onSubmit={onCreate}>
          <span className="paste-icon"><Icon name="link" /></span>
          <input type="url" required value={link} placeholder="https://www.instagram.com/reel/…" aria-label="Reel link"
            onChange={(e) => setLink(e.target.value)} />
          <input type="text" className="name" maxLength={60} value={newName} aria-label="Template name"
            placeholder="Name (optional)" onChange={(e) => setNewName(e.target.value)} />
          <button className="primary" disabled={!!busy}>Make template</button>
        </form>
        <ol className="steps">
          <li><b>1</b> Paste a link</li>
          <li><b>2</b> Add your photos and videos</li>
          <li><b>3</b> Edit, then export</li>
        </ol>
      </section>

      {saved.length > 0 && (
        <section className="library">
          <h2 className="eyebrow">Your templates</h2>
          <ul>
            {saved.map((item) => (
              <li key={item.id}>
                <button type="button" className="card" disabled={!!busy} onClick={() => onPick(item.id)}>
                  <img src={frameUrl(item.id, 1)} alt="" />
                  <span>{item.name || item.id}</span>
                </button>
                <button type="button" className="icon-button danger" aria-label={`Delete ${item.name || item.id}`}
                  title="Delete" disabled={!!busy} onClick={() => onDelete(item)}>
                  <Icon name="trash" size={15} />
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
