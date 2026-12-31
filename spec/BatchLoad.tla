----------------------------- MODULE BatchLoad -----------------------------
(* Several workers load batches of invoices. A worker may crash, or stall so
   long that its lease runs out and another worker takes the same batch.
   Question: can the rows of one batch land twice?

   Mode "naive"    write the rows, then mark the batch done, in two steps
   Mode "atomic"   both in one transaction
   Mode "guarded"  one transaction, and only if the batch is not done yet
                   (this is commit_batch in src/conversion/loader.py)       *)
EXTENDS Naturals

CONSTANTS Workers, Batches, Mode, MaxCrashes, MaxStalls

VARIABLES
    status,     \* status[b]: "pending", "claimed" or "done"
    copies,     \* copies[b]: how many times the rows of b are in the target
    pc,         \* pc[w]: "idle", "working" or "written"
    holding,    \* holding[w]: the batch w believes it owns
    crashes,    \* crashes so far
    stalls      \* leases that ran out while the worker was still alive

vars == <<status, copies, pc, holding, crashes, stalls>>

None == "none"

Init ==
    /\ status = [b \in Batches |-> "pending"]
    /\ copies = [b \in Batches |-> 0]
    /\ pc = [w \in Workers |-> "idle"]
    /\ holding = [w \in Workers |-> None]
    /\ crashes = 0
    /\ stalls = 0

HeldByLiveWorker(b) == \E w \in Workers : holding[w] = b

(* Take a pending batch, or one whose lease has run out. *)
Claim(w, b) ==
    /\ pc[w] = "idle"
    /\ \/ status[b] = "pending" /\ stalls' = stalls
       \/ status[b] = "claimed" /\ ~HeldByLiveWorker(b) /\ stalls' = stalls
       \/ /\ status[b] = "claimed"
          /\ HeldByLiveWorker(b)
          /\ stalls < MaxStalls
          /\ stalls' = stalls + 1
    /\ status' = [status EXCEPT ![b] = "claimed"]
    /\ pc' = [pc EXCEPT ![w] = "working"]
    /\ holding' = [holding EXCEPT ![w] = b]
    /\ UNCHANGED <<copies, crashes>>

Release(w) ==
    /\ pc' = [pc EXCEPT ![w] = "idle"]
    /\ holding' = [holding EXCEPT ![w] = None]

NaiveWrite(w) ==
    /\ Mode = "naive"
    /\ pc[w] = "working"
    /\ copies' = [copies EXCEPT ![holding[w]] = @ + 1]
    /\ pc' = [pc EXCEPT ![w] = "written"]
    /\ UNCHANGED <<status, holding, crashes, stalls>>

NaiveMark(w) ==
    /\ pc[w] = "written"
    /\ status' = [status EXCEPT ![holding[w]] = "done"]
    /\ Release(w)
    /\ UNCHANGED <<copies, crashes, stalls>>

AtomicCommit(w) ==
    /\ Mode = "atomic"
    /\ pc[w] = "working"
    /\ copies' = [copies EXCEPT ![holding[w]] = @ + 1]
    /\ status' = [status EXCEPT ![holding[w]] = "done"]
    /\ Release(w)
    /\ UNCHANGED <<crashes, stalls>>

GuardedCommit(w) ==
    /\ Mode = "guarded"
    /\ pc[w] = "working"
    /\ IF status[holding[w]] = "claimed"
       THEN /\ copies' = [copies EXCEPT ![holding[w]] = @ + 1]
            /\ status' = [status EXCEPT ![holding[w]] = "done"]
       ELSE UNCHANGED <<copies, status>>
    /\ Release(w)
    /\ UNCHANGED <<crashes, stalls>>

Crash(w) ==
    /\ pc[w] # "idle"
    /\ crashes < MaxCrashes
    /\ crashes' = crashes + 1
    /\ Release(w)
    /\ UNCHANGED <<status, copies, stalls>>

AllDone == \A b \in Batches : status[b] = "done"

Finished ==
    /\ AllDone
    /\ \A w \in Workers : pc[w] = "idle"
    /\ UNCHANGED vars

Finish(w) == NaiveWrite(w) \/ NaiveMark(w) \/ AtomicCommit(w) \/ GuardedCommit(w)

Next ==
    \/ \E w \in Workers, b \in Batches : Claim(w, b)
    \/ \E w \in Workers : Finish(w) \/ Crash(w)
    \/ Finished

Spec ==
    /\ Init
    /\ [][Next]_vars
    /\ WF_vars(\E w \in Workers, b \in Batches : Claim(w, b))
    /\ \A w \in Workers : WF_vars(Finish(w))

-----------------------------------------------------------------------------
(* What must always be true *)
NoDuplicates == \A b \in Batches : copies[b] <= 1
NoLoss == \A b \in Batches : status[b] = "done" => copies[b] >= 1

(* What must happen in the end *)
EventuallyLoaded == <>AllDone
=============================================================================
