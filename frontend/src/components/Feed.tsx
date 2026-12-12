import { useCallback, useEffect, useState } from 'react'
import {
  deletePost,
  getFeed,
  getProfile,
  setFollowing,
  setLiked,
  type FeedScope,
  type Post,
  type Profile,
} from '../api'

interface Props {
  /** Show one person's posts instead of a feed. */
  username: string | null
  onOpenUser: (username: string | null) => void
}

const SCOPES: { id: FeedScope; label: string }[] = [
  { id: 'following', label: 'Following' },
  { id: 'everyone', label: 'Everyone' },
  { id: 'mine', label: 'My posts' },
]

export default function Feed({ username, onOpenUser }: Props) {
  const [scope, setScope] = useState<FeedScope>('following')
  const [posts, setPosts] = useState<Post[]>([])
  const [profile, setProfile] = useState<Profile | null>(null)
  const [loading, setLoading] = useState(true)
  const [more, setMore] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(
    async (before?: string) => {
      setLoading(true)
      setError(null)
      try {
        const page = await getFeed(username ? { user: username, before } : { scope, before })
        setPosts((ps) => (before ? [...ps, ...page] : page))
        setMore(page.length === 20)
      } catch (e) {
        setError(`Could not load the feed: ${(e as Error).message}`)
      } finally {
        setLoading(false)
      }
    },
    [scope, username],
  )

  useEffect(() => {
    load()
  }, [load])

  useEffect(() => {
    setProfile(null)
    if (username) getProfile(username).then(setProfile, (e: Error) => setError(e.message))
  }, [username])

  const replace = (p: Post) => setPosts((ps) => ps.map((x) => (x.id === p.id ? p : x)))

  const toggleLike = async (p: Post) => {
    // Show the change straight away; the server's answer settles the count.
    replace({ ...p, liked_by_me: !p.liked_by_me, likes: p.likes + (p.liked_by_me ? -1 : 1) })
    try {
      replace(await setLiked(p.id, !p.liked_by_me))
    } catch (e) {
      replace(p)
      setError((e as Error).message)
    }
  }

  const remove = async (p: Post) => {
    try {
      await deletePost(p.id)
      setPosts((ps) => ps.filter((x) => x.id !== p.id))
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const toggleFollow = async () => {
    if (!profile) return
    try {
      setProfile(await setFollowing(profile.username, !profile.followed_by_me))
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return (
    <main className="feed">
      {username ? (
        <div className="profile-head">
          <button className="link" onClick={() => onOpenUser(null)}>
            ← Feed
          </button>
          <h2>@{username}</h2>
          {profile && (
            <>
              <span className="muted small">
                {profile.posts} posts · {profile.followers} followers · {profile.following} following
              </span>
              {!profile.is_me && (
                <button className={profile.followed_by_me ? 'secondary' : 'primary'} onClick={toggleFollow}>
                  {profile.followed_by_me ? 'Following' : 'Follow'}
                </button>
              )}
            </>
          )}
        </div>
      ) : (
        <div className="chips" role="tablist" aria-label="Feed">
          {SCOPES.map((s) => (
            <button
              key={s.id}
              role="tab"
              aria-selected={scope === s.id}
              className={scope === s.id ? 'chip active' : 'chip'}
              onClick={() => setScope(s.id)}
            >
              {s.label}
            </button>
          ))}
        </div>
      )}

      {error && (
        <div className="error" role="alert">
          {error}
          <button className="link" onClick={() => setError(null)}>
            Dismiss
          </button>
        </div>
      )}

      {!loading && !posts.length && (
        <p className="muted center">
          {username
            ? 'No posts yet.'
            : scope === 'following'
              ? 'Nothing here yet. Follow people in the People tab, or share an outfit from the Outfits tab.'
              : scope === 'mine'
                ? 'Share an outfit from the Outfits tab and it shows up here.'
                : 'No one has shared an outfit yet.'}
        </p>
      )}

      <ul className="posts">
        {posts.map((p) => (
          <li key={p.id} className="post">
            <div className="post-head">
              <button className="post-author" onClick={() => onOpenUser(p.author.username)}>
                @{p.author.username}
              </button>
              <time className="muted small" dateTime={p.created_at}>
                {new Date(p.created_at.endsWith('Z') ? p.created_at : `${p.created_at}Z`).toLocaleDateString()}
              </time>
            </div>
            <div className="post-image">
              <img src={p.image_url} alt={p.caption || `Outfit by ${p.author.username}`} loading="lazy" />
            </div>
            <ul className="post-garments" aria-label="Wearing">
              {p.garments.map((g) => (
                <li key={g.image_url} title={g.name}>
                  <img src={g.image_url} alt={g.name} loading="lazy" />
                </li>
              ))}
            </ul>
            {p.caption && <p className="post-caption">{p.caption}</p>}
            <div className="post-actions">
              <button
                className={p.liked_by_me ? 'like liked' : 'like'}
                aria-pressed={p.liked_by_me}
                onClick={() => toggleLike(p)}
              >
                {p.liked_by_me ? '♥' : '♡'} {p.likes}
              </button>
              {(scope === 'mine' || profile?.is_me) && (
                <button className="link danger-text small" onClick={() => remove(p)}>
                  Delete
                </button>
              )}
            </div>
          </li>
        ))}
      </ul>

      {more && (
        <div className="center">
          <button className="secondary" disabled={loading} onClick={() => load(posts[posts.length - 1]?.created_at)}>
            {loading ? 'Loading…' : 'Load more'}
          </button>
        </div>
      )}
    </main>
  )
}
