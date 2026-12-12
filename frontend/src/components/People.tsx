import { useEffect, useState } from 'react'
import { listPeople, setFollowing, type Profile } from '../api'

export default function People({ onOpenUser }: { onOpenUser: (username: string) => void }) {
  const [q, setQ] = useState('')
  const [people, setPeople] = useState<Profile[]>([])
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const t = setTimeout(() => {
      listPeople(q).then(setPeople, (e: Error) => setError(e.message))
    }, 200)
    return () => clearTimeout(t)
  }, [q])

  const toggle = async (p: Profile) => {
    try {
      const updated = await setFollowing(p.username, !p.followed_by_me)
      setPeople((ps) => ps.map((x) => (x.id === p.id ? updated : x)))
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return (
    <main className="people">
      <input
        className="search"
        type="search"
        placeholder="Find people by username"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        aria-label="Find people"
      />
      {error && (
        <div className="error" role="alert">
          {error}
        </div>
      )}
      {people.length ? (
        <ul className="people-list">
          {people.map((p) => (
            <li key={p.id}>
              <button className="post-author" onClick={() => onOpenUser(p.username)}>
                @{p.username}
              </button>
              <span className="muted small">
                {p.posts} posts · {p.followers} followers
              </span>
              <button className={p.followed_by_me ? 'secondary' : 'primary'} onClick={() => toggle(p)}>
                {p.followed_by_me ? 'Following' : 'Follow'}
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <p className="muted center">{q ? 'No one matches.' : 'No one else is here yet.'}</p>
      )}
    </main>
  )
}
