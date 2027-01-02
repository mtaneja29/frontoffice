-- The clean source tables, with the same columns as the CSV files in data/clean.
DROP TABLE IF EXISTS transactions, inactive_players, player_games, games, positions,
    players, teams;

CREATE TABLE teams (
    team_id      integer PRIMARY KEY,
    abbreviation text NOT NULL UNIQUE,
    name         text NOT NULL,
    conference   text NOT NULL CHECK (conference IN ('East', 'West'))
);

CREATE TABLE players (
    player_id integer PRIMARY KEY,
    name      text NOT NULL
);

CREATE TABLE positions (
    player_id integer NOT NULL REFERENCES players,
    season    integer NOT NULL,
    position  text NOT NULL,
    PRIMARY KEY (player_id, season)
);

CREATE TABLE games (
    game_id      text PRIMARY KEY,
    season       integer NOT NULL,
    season_type  text NOT NULL,
    game_date    date NOT NULL,
    home_team_id integer NOT NULL REFERENCES teams,
    away_team_id integer NOT NULL REFERENCES teams,
    -- Empty until the game is played.
    home_points  integer,
    away_points  integer,
    CHECK (home_team_id <> away_team_id),
    CHECK (home_points <> away_points)
);
CREATE INDEX games_by_date ON games (game_date);

CREATE TABLE player_games (
    game_id   text NOT NULL REFERENCES games,
    player_id integer NOT NULL REFERENCES players,
    team_id   integer NOT NULL REFERENCES teams,
    minutes   integer NOT NULL,
    fgm       integer NOT NULL,
    fga       integer NOT NULL,
    fg3m      integer NOT NULL,
    fg3a      integer NOT NULL,
    ftm       integer NOT NULL,
    fta       integer NOT NULL,
    oreb      integer NOT NULL,
    dreb      integer NOT NULL,
    ast       integer NOT NULL,
    stl       integer NOT NULL,
    blk       integer NOT NULL,
    tov       integer NOT NULL,
    pf        integer NOT NULL,
    pts       integer NOT NULL,
    PRIMARY KEY (game_id, player_id)
);
CREATE INDEX player_games_by_player ON player_games (player_id);

CREATE TABLE inactive_players (
    game_id   text NOT NULL REFERENCES games,
    player_id integer NOT NULL REFERENCES players,
    team_id   integer NOT NULL REFERENCES teams,
    PRIMARY KEY (game_id, player_id)
);

CREATE TABLE transactions (
    transaction_id   integer PRIMARY KEY,
    transaction_date date NOT NULL,
    kind             text NOT NULL,
    player_id        integer REFERENCES players,
    from_team_id     integer REFERENCES teams,
    to_team_id       integer REFERENCES teams,
    deal_id          text,
    is_ten_day       boolean NOT NULL,
    description      text NOT NULL,
    is_superseded    boolean NOT NULL,
    CHECK ((kind = 'Trade') = (deal_id IS NOT NULL))
);
CREATE INDEX transactions_by_date ON transactions (transaction_date);
