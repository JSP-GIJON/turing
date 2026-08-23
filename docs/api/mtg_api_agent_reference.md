# Magic: The Gathering API --- Agent Reference

Source: https://docs.magicthegathering.io/

> Compact Markdown reference prepared from the public MTG API
> documentation for use as context by an AI agent.

## Getting Started

The Magic: The Gathering API provides information about Magic cards and
sets.

Base API domain:

`https://api.magicthegathering.io`

Endpoint pattern:

`https://api.magicthegathering.io/<version>/<resource>`

Current documented version:

`v1`

Example:

`https://api.magicthegathering.io/v1/cards`

API access is performed over HTTPS.

## Main endpoints

  Endpoint                     Purpose
  ---------------------------- ------------------------------
  `GET /v1/cards`              Search/list cards
  `GET /v1/cards/:id`          Retrieve one card
  `GET /v1/sets`               Search/list sets
  `GET /v1/sets/:id`           Retrieve one set
  `GET /v1/sets/:id/booster`   Generate a booster for a set
  `GET /v1/types`              List card types
  `GET /v1/subtypes`           List subtypes
  `GET /v1/supertypes`         List supertypes
  `GET /v1/formats`            List game formats

## Rate limits

Third-party applications are documented as being limited to **5000
requests per hour**.

When the limit is exceeded the API can return:

``` http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{
  "message": "Rate Limit Exceeded"
}
```

Useful rate-limit response headers include:

-   `Ratelimit-Limit`
-   `Ratelimit-Remaining`

## HTTP errors

  Code    Meaning
  ------- ---------------------------------
  `400`   Bad Request
  `403`   Forbidden / rate limit exceeded
  `404`   Resource not found
  `500`   Server error
  `503`   Service temporarily unavailable

Typical error object:

``` json
{
  "status": 404,
  "error": "error message here"
}
```

## Response and pagination headers

The API may return:

-   `Link`: pagination links (`prev`, `last`, `next`, `first`)
-   `Page-Size`: number of elements requested per page
-   `Count`: elements returned
-   `Total-Count`: total elements across pages
-   `Ratelimit-Limit`
-   `Ratelimit-Remaining`

Example:

``` http
HTTP/1.1 200 OK
Link: <http://api.magicthegathering.io/v1/cards?page=311>; rel="last",
      <http://api.magicthegathering.io/v1/cards?page=2>; rel="next"
Page-Size: 100
Count: 100
Total-Count: 31090
Ratelimit-Limit: 5000
Ratelimit-Remaining: 4999
```

# Cards

## `GET /v1/cards`

Returns cards matching the supplied filters.

A request returns at most **100 cards per page**. Use `page` to
paginate. `pageSize` defaults to and is capped at 100.

Example:

``` bash
curl "https://api.magicthegathering.io/v1/cards"
```

Filtered example:

``` bash
curl "https://api.magicthegathering.io/v1/cards?supertypes=legendary&types=creature&colors=red,white"
```

Pagination:

``` bash
curl "https://api.magicthegathering.io/v1/cards?page=50&pageSize=50"
```

## Card filtering semantics

For singular-valued fields such as `rarity`, `set`, and `name`, multiple
alternatives use logical OR.

For fields that can contain multiple values, such as `colors`,
`supertypes`, and `subtypes`:

-   `|` means logical OR.
-   `,` means logical AND.

Examples:

``` text
colors=red|white|blue
```

means red OR white OR blue.

``` text
colors=red,white,blue
```

means red AND white AND blue.

## Card query parameters

### `name`

Card name. For split, double-faced, and flip cards, one side's name can
identify the corresponding sub-card record.

### `layout`

Possible documented values include:

-   `normal`
-   `split`
-   `flip`
-   `double-faced`
-   `token`
-   `plane`
-   `scheme`
-   `phenomenon`
-   `leveler`
-   `vanguard`
-   `aftermath`

### `cmc`

Converted mana cost. Numeric.

### `colors`

Card colors.

### `colorIdentity`

Color identity represented by color codes. For example:

``` json
["R", "U"]
```

Color identity also takes colors appearing in rules text into account.

### `type`

Full current card type line.

### `supertypes`

Examples:

-   Basic
-   Legendary
-   Snow
-   World
-   Ongoing

### `types`

Examples:

-   Instant
-   Sorcery
-   Artifact
-   Creature
-   Enchantment
-   Land
-   Planeswalker

### `subtypes`

Examples include Human, Rat, Squirrel, Aura, Equipment, Trap, Arcane,
etc.

### `rarity`

Examples:

-   Common
-   Uncommon
-   Rare
-   Mythic Rare
-   Special
-   Basic Land

### `set`

Set code.

### `setName`

Set name.

### `text`

Rules/oracle text. It may contain mana symbols and other symbols.

### `flavor`

Flavor text.

### `artist`

Artist.

### `number`

Collector/card number. Treat as a string because it may contain letters.

### `power`

Creature power. Treat as a string because values such as `1+*` are
possible.

### `toughness`

Creature toughness. Treat as a string.

### `loyalty`

Planeswalker loyalty.

### `language`

Printed language. Can be combined with `name` when searching foreign
names.

### `gameFormat`

Format such as Commander, Standard, Legacy, etc.

When supplied, legality defaults to `Legal` unless another legality is
supplied.

### `legality`

Examples include:

-   Legal
-   Banned
-   Restricted

### `page`

Page number.

### `pageSize`

Number of records returned per page. Maximum documented value: 100.

### `orderBy`

Response ordering field.

### `random`

Fetch a random number of cards, controlled by `pageSize`.

### `contains`

Require the presence of a field, e.g. `imageUrl`.

### `id`

Unique card ID generated from a SHA1 hash based on set code, card name,
and card image name.

### `multiverseid`

Multiverse ID corresponding to Wizards' Gatherer where available.

## Additional card response fields

These fields can occur in card responses but are not documented as
general query parameters:

-   `names`
-   `manaCost`
-   `variations`
-   `imageUrl`
-   `watermark`
-   `border`
-   `timeshifted`
-   `hand`
-   `life`
-   `reserved`
-   `releaseDate`
-   `starter`
-   `rulings`
-   `foreignNames`
-   `printings`
-   `originalText`
-   `originalType`
-   `legalities`
-   `source`

Important structures:

### `rulings`

Array of objects containing a date and ruling text.

``` json
{
  "date": "2016-04-08",
  "text": "..."
}
```

### `foreignNames`

May contain translations/printings in other languages.

Typical fields:

``` json
{
  "name": "...",
  "language": "Spanish",
  "multiverseid": 123456
}
```

### `printings`

Array of set codes in which the card was printed.

### `legalities`

Array describing legality by format.

## Example card response shape

``` json
{
  "cards": [
    {
      "name": "Archangel Avacyn",
      "names": [
        "Archangel Avacyn",
        "Avacyn, the Purifier"
      ],
      "manaCost": "{3}{W}{W}",
      "cmc": 5,
      "colors": ["White"],
      "colorIdentity": ["W"],
      "type": "Legendary Creature — Angel",
      "supertypes": ["Legendary"],
      "types": ["Creature"],
      "subtypes": ["Angel"],
      "rarity": "Mythic Rare",
      "set": "SOI",
      "text": "...",
      "artist": "James Ryman",
      "number": "5a",
      "power": "4",
      "toughness": "4",
      "layout": "double-faced",
      "multiverseid": 409741,
      "imageUrl": "...",
      "rulings": [],
      "foreignNames": [],
      "printings": ["SOI"],
      "originalText": "...",
      "originalType": "Legendary Creature — Angel",
      "id": "..."
    }
  ]
}
```

# Retrieve one card

## `GET /v1/cards/:id`

Returns a specific card using an ID or multiverse ID.

Example:

``` bash
curl "https://api.magicthegathering.io/v1/cards/386616"
```

Typical response:

``` json
{
  "card": {
    "name": "Narset, Enlightened Master",
    "manaCost": "{3}{U}{R}{W}",
    "cmc": 6,
    "colors": ["White", "Blue", "Red"],
    "type": "Legendary Creature — Human Monk"
  }
}
```

# Sets

## `GET /v1/sets`

Returns sets.

Documented queryable fields:

-   `name`
-   `block`

Multiple names or blocks can be separated with `|`.

Example:

``` bash
curl "https://api.magicthegathering.io/v1/sets"
```

Filter:

``` bash
curl "https://api.magicthegathering.io/v1/sets?name=khans"
```

Pagination:

``` bash
curl "https://api.magicthegathering.io/v1/sets?page=2&pageSize=10"
```

## Set response fields

Possible fields include:

-   `code`
-   `name`
-   `gathererCode`
-   `oldCode`
-   `magicCardsInfoCode`
-   `releaseDate`
-   `border`
-   `type`
-   `onlineOnly`
-   `booster`
-   `block`

Documented set types include:

-   core
-   expansion
-   reprint
-   box
-   un
-   from the vault
-   premium deck
-   duel deck
-   starter
-   commander
-   planechase
-   archenemy
-   promo
-   vanguard
-   masters

Example set:

``` json
{
  "code": "KTK",
  "name": "Khans of Tarkir",
  "type": "expansion",
  "border": "black",
  "releaseDate": "2014-09-26",
  "block": "Khans of Tarkir"
}
```

# Retrieve one set

## `GET /v1/sets/:id`

Returns a set using its set code.

Example:

``` bash
curl "https://api.magicthegathering.io/v1/sets/ktk"
```

# Generate booster

## `GET /v1/sets/:id/booster`

Returns cards representing a booster pack for a set. Its rarity
composition is based on the set's `booster` definition.

Example:

``` bash
curl "https://api.magicthegathering.io/v1/sets/ktk/booster"
```

# Taxonomy endpoints

## `GET /v1/types`

Returns card types.

Example:

``` bash
curl "https://api.magicthegathering.io/v1/types"
```

Typical values include:

``` text
Artifact
Conspiracy
Creature
Enchantment
Instant
Land
Phenomenon
Plane
Planeswalker
Scheme
Sorcery
Tribal
Vanguard
```

## `GET /v1/subtypes`

Returns known card subtypes.

``` bash
curl "https://api.magicthegathering.io/v1/subtypes"
```

## `GET /v1/supertypes`

Returns known card supertypes.

``` bash
curl "https://api.magicthegathering.io/v1/supertypes"
```

## `GET /v1/formats`

Returns known Magic formats.

``` bash
curl "https://api.magicthegathering.io/v1/formats"
```

# SDKs

The documentation lists SDKs for several languages, including:

-   Ruby
-   Python
-   JavaScript
-   .NET
-   Java
-   PHP
-   Kotlin
-   Go
-   Swift
-   TypeScript

For an AI agent, direct HTTP calls are usually sufficient unless the
runtime already uses one of these SDKs.

# Agent-oriented usage guidance

## Search for a card

Use:

``` http
GET https://api.magicthegathering.io/v1/cards?name=<card-name>
```

Example:

``` bash
curl "https://api.magicthegathering.io/v1/cards?name=Black%20Lotus"
```

## Search by characteristics

Example: legendary red/white creatures:

``` bash
curl "https://api.magicthegathering.io/v1/cards?supertypes=legendary&types=creature&colors=red,white"
```

## Retrieve an exact known card

If an `id` or `multiverseid` is known:

``` http
GET /v1/cards/:id
```

This is preferable to a broad search when the exact identifier is
available.

## Pagination strategy

When searching large result sets:

1.  Set `pageSize=100`.
2.  Read `Total-Count`.
3.  Follow the `Link` header or increment `page`.
4.  Stop once all required records have been collected.
5.  Avoid unnecessary requests because the API is rate-limited.

## Important implementation notes for agents

-   Treat `number`, `power`, and `toughness` as strings.
-   Do not assume every optional field exists.
-   `imageUrl` may be absent.
-   `foreignNames` is not guaranteed for every card/set printing.
-   `multiverseid` is not guaranteed.
-   Handle HTTP 403 as a possible rate-limit condition.
-   Handle 404 without assuming the API itself is unavailable.
-   Use pagination for `/cards`; a single request is not a complete
    database dump.
-   Prefer exact IDs when available.
-   URL-encode query values.
-   Preserve Unicode in card type lines and card names.
-   Cache stable card/set information when appropriate to reduce API
    calls.

# Minimal tool contract for an AI agent

An agent integrating this API can conceptually expose a tool such as:

``` json
{
  "name": "search_mtg_cards",
  "description": "Search Magic: The Gathering cards using the MTG API",
  "parameters": {
    "name": "string | null",
    "colors": "string | null",
    "types": "string | null",
    "subtypes": "string | null",
    "supertypes": "string | null",
    "set": "string | null",
    "rarity": "string | null",
    "gameFormat": "string | null",
    "legality": "string | null",
    "page": "integer | null",
    "pageSize": "integer | null"
  }
}
```

The implementation should translate non-null parameters into query
parameters for:

`GET https://api.magicthegathering.io/v1/cards`

A second exact-lookup tool can call:

`GET https://api.magicthegathering.io/v1/cards/:id`

A third set-search tool can call:

`GET https://api.magicthegathering.io/v1/sets`

------------------------------------------------------------------------

## Source

Magic: The Gathering API documentation:
`https://docs.magicthegathering.io/`

This file is a compact, agent-oriented reference rather than a verbatim
reproduction of the documentation.
