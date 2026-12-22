CREATE TABLE IF NOT EXISTS users (
    id BIGSERIAL PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,

    role VARCHAR(20) NOT NULL DEFAULT 'user'
        CHECK (role IN ('user', 'moderator', 'admin')),

    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


CREATE TABLE IF NOT EXISTS categories (
    id BIGSERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


CREATE TABLE IF NOT EXISTS posts (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(id) ON DELETE SET NULL,
    category_id BIGINT REFERENCES categories(id) ON DELETE SET NULL,

    title VARCHAR(200) NOT NULL,
    content TEXT NOT NULL,

    status VARCHAR(20) NOT NULL DEFAULT 'published'
        CHECK (status IN ('draft', 'published', 'hidden')),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


CREATE TABLE IF NOT EXISTS comments (
    id BIGSERIAL PRIMARY KEY,
    post_id BIGINT NOT NULL
        REFERENCES posts(id) ON DELETE CASCADE,

    user_id BIGINT REFERENCES users(id) ON DELETE SET NULL,

    parent_comment_id BIGINT
        REFERENCES comments(id) ON DELETE CASCADE,

    content TEXT NOT NULL,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


CREATE TABLE IF NOT EXISTS tags (
    id BIGSERIAL PRIMARY KEY,
    name VARCHAR(50) NOT NULL UNIQUE
);


CREATE TABLE IF NOT EXISTS post_tags (
    post_id BIGINT NOT NULL
        REFERENCES posts(id) ON DELETE CASCADE,

    tag_id BIGINT NOT NULL
        REFERENCES tags(id) ON DELETE CASCADE,

    PRIMARY KEY (post_id, tag_id)
);


CREATE TABLE IF NOT EXISTS attachments (
    id BIGSERIAL PRIMARY KEY,

    post_id BIGINT REFERENCES posts(id) ON DELETE CASCADE,
    comment_id BIGINT REFERENCES comments(id) ON DELETE CASCADE,

    file_name VARCHAR(255) NOT NULL,
    s3_key TEXT NOT NULL UNIQUE,
    mime_type VARCHAR(100),
    file_size BIGINT NOT NULL CHECK (file_size > 0),

    uploaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CHECK (
        (post_id IS NOT NULL AND comment_id IS NULL)
        OR
        (post_id IS NULL AND comment_id IS NOT NULL)
    )
);


CREATE TABLE IF NOT EXISTS post_reactions (
    id BIGSERIAL PRIMARY KEY,

    user_id BIGINT NOT NULL
        REFERENCES users(id) ON DELETE CASCADE,

    post_id BIGINT NOT NULL
        REFERENCES posts(id) ON DELETE CASCADE,

    reaction_type VARCHAR(20) NOT NULL
        CHECK (reaction_type IN ('like', 'dislike')),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (user_id, post_id)
);

CREATE INDEX IF NOT EXISTS idx_posts_user
    ON posts(user_id);

CREATE INDEX IF NOT EXISTS idx_posts_category
    ON posts(category_id);

CREATE INDEX IF NOT EXISTS idx_posts_created
    ON posts(created_at DESC);

CREATE INDEX IF NOT EXISTS idx_comments_post
    ON comments(post_id);

CREATE INDEX IF NOT EXISTS idx_comments_parent
    ON comments(parent_comment_id);

CREATE INDEX IF NOT EXISTS idx_attachments_post
    ON attachments(post_id);
