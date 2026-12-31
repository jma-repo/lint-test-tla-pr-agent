--------------------------- MODULE WatermarkSync ---------------------------
(* An incremental sync copies rows with updated_at above a watermark. The
   source stamps a row when it is written, but others only see the row after
   its transaction commits. So an old timestamp can appear late.
   Question: can the watermark pass a row that was never copied?

   Mode "lookback"  watermark = newest timestamp seen, read again from Lag
                    ticks before it. Lag = 0 is the naive version.
                    (pull_lookback in src/conversion/sync.py)
   Mode "safe"      watermark stays below every open transaction and below
                    the current tick. (pull in src/conversion/sync.py)     *)
EXTENDS Integers, FiniteSets

CONSTANTS Changes, Mode, Lag, MaxClock, MaxOpen

VARIABLES
    clock,      \* the current tick
    state,      \* state[c]: "new", "open" or "committed"
    stamp,      \* stamp[c]: updated_at, or -1 while c is new
    synced,     \* the set of changes already copied to the target
    watermark

vars == <<clock, state, stamp, synced, watermark>>

Init ==
    /\ clock = 0
    /\ state = [c \in Changes |-> "new"]
    /\ stamp = [c \in Changes |-> -1]
    /\ synced = {}
    /\ watermark = -1

Tick ==
    /\ clock < MaxClock
    /\ clock' = clock + 1
    /\ UNCHANGED <<state, stamp, synced, watermark>>

Begin(c) ==
    /\ state[c] = "new"
    /\ state' = [state EXCEPT ![c] = "open"]
    /\ stamp' = [stamp EXCEPT ![c] = clock]
    /\ UNCHANGED <<clock, synced, watermark>>

(* Assumption: no transaction commits after being open longer than MaxOpen. *)
Commit(c) ==
    /\ state[c] = "open"
    /\ clock - stamp[c] <= MaxOpen
    /\ state' = [state EXCEPT ![c] = "committed"]
    /\ UNCHANGED <<clock, stamp, synced, watermark>>

Committed == {c \in Changes : state[c] = "committed"}
Open == {c \in Changes : state[c] = "open"}

Smallest(S) == CHOOSE x \in S : \A y \in S : x <= y
Largest(S) == CHOOSE x \in S : \A y \in S : x >= y

(* The next pull reads only rows stamped above this line. *)
ReadingLine == IF Mode = "lookback" THEN watermark - Lag ELSE watermark

Pull ==
    /\ synced' = synced \union {c \in Committed : stamp[c] > ReadingLine}
    /\ watermark' =
         IF Mode = "safe"
         THEN Smallest({clock} \union {stamp[c] : c \in Open}) - 1
         ELSE IF Committed = {} THEN watermark
         ELSE Largest({stamp[c] : c \in Committed})
    /\ UNCHANGED <<clock, state, stamp>>

Next ==
    \/ Tick
    \/ \E c \in Changes : Begin(c) \/ Commit(c)
    \/ Pull

Spec == Init /\ [][Next]_vars

-----------------------------------------------------------------------------
(* A committed row below the reading line will never be read again,
   so it must have been copied already. *)
NothingSkipped == \A c \in Committed : stamp[c] <= ReadingLine => c \in synced
=============================================================================
