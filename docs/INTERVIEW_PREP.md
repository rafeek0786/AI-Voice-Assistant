# Interview preparation

1. **Which part uses ML?** Actual offline PocketSphinx acoustic/language recognition. Replies use explicit intent/FAQ logic, not an undisclosed LLM.
2. **Why review transcripts?** Recognition errors can alter requested actions; speech does not establish identity or consent to execute.
3. **How are launches safe?** Full-match intent rules, exactly two system executables, no user arguments, shell=False and separate confirmation.
4. **How is web search constrained?** Fixed HTTPS domain, query URL-encoding and separate external-submission confirmation.
5. **How is old authority prevented?** New/invalid input or transcription attempts clear pending actions; confirmation consumes the pending action before execution.
6. **What works offline?** ASR/model, time/date/FAQ and installed-voice synthesis. Web search explicitly uses the network after consent.
7. **How do you handle microphone denial?** Explain it; typed input stays available and is labelled separately. No invented transcript.
8. **Why a speech worker?** Fixed local module,20second timeout, private owned output and stdin text, keeping response content out of process arguments.
9. **What did tests prove?** Native decoder initialization plus intent, adapter, error, cleanup, source and UI regressions. Not real mic accuracy or audible hardware success.
10. **What would improve it?** Consented representative speech evaluation, measured command error rates and broader reviewed intents—without weakening explicit action authority.
