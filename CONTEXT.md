# Tennis Prediction & Betting Market System

An automated, conversational betting system that calculates true tennis probabilities using machine learning to identify and exploit inefficiencies (such as favorite-longshot bias) in prediction markets via limit orders.

## Language

**Match**:
A completed tennis contest between two players, containing pre-match features (ELO ratings, surface, player hands) and post-match outcomes (score, stats).
_Avoid_: Game, tournament fixture, event

**Challenger Tour**:
A professional tennis circuit one tier below the ATP Tour, used as a crucial source of historical player performance and qualifier form data.
_Avoid_: Minor league, secondary tour

**Market Contract**:
A prediction market instrument representing a binary outcome (e.g., "Will Player A win the match?") with an associated implied probability derived from the limit order book.
_Avoid_: Bet, ticket, wager, share

**Edge**:
The positive mathematical difference between the machine learning model's calculated true probability of an event and the market contract's implied probability.
_Avoid_: Margin, markup, profit spread

**Dynamic K-Factor**:
The variable multiplier used in ELO calculations to adjust rating update speeds based on player experience and inactivity, scaling between 24 for veterans and 48 for newcomers/returning players.
_Avoid_: Learning rate, rating speed, update multiplier

**Stink Bid**:
A limit order submitted at a significantly lower price than the active market level to catch transient panic selling during live match fluctuations.
_Avoid_: Lowball bet, deep limit order, trash bid

**Player State Profile**:
The historical pre-computed performance metrics of a tennis player stored at a specific point in time, containing overall and surface-specific ELO ratings, career match counts, and dynamic K-factor status.
_Avoid_: Player rating, ELO record, bio sheet.

**Head-to-Head (H2H)**:
The exact historical professional match record and win-loss split between two specific tennis players calculated across their career.
_Avoid_: Rivalry count, historical record, career split.


