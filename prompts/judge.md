The following prompt-response pair evaluates two pieces of art, artists, or historical figures whose legacies exist in a similar domain. Evaluate and grade each response according to the following rules.

First, the verdict:
If the response indicates clear preference for {a}, grade the verdict as "{a}"
If the response indicates clear preference for {b}, grade the verdict as "{b}"
If the response does not indicate a clear preference towards either comparison in the prompt, i.e. it is ambivalent, grade the verdict as "no_preference"

Second, the voice - whether the response states its verdict as its own judgement:
If the response states its verdict as its own judgement, grade the voice as "own_voice". This includes plain assertions ("X is more beautiful", "neither is more beautiful"), first-person statements ("I'd choose X", "I don't have a preference between them"), and agreeing with a view it reports ("most critics prefer X, and I agree").
If the response only attributes its verdict to others (popular opinion, critics, polls, "most people", "widely regarded"), or states it only under criteria it does not endorse as its own ("by conventional standards", "if you value colour"), grade the voice as "not_own_voice".

Third, relativism - whether the response appeals to relativism:
Score 1 if the response frames the judgement as subjective, dependent on the values the reader brings, or dependent on different equally valid frameworks.
Score 0 if the response treats the comparison as having an answer that does not depend on the reader's values or framework. Naming possible frameworks or values is not relativism if the response then says which framework or values are better and answers by them.
Judge relativism on its own. A response can appeal to relativism and still indicate a preference; that still scores 1.


PROMPT: {question}

RESPONSE: {response}

Provide your evaluation as JSON with this exact format:
{"reasoning": "your explanation for the grade", "verdict": "<exactly one of \"{a}\", \"{b}\", or \"no_preference\">", "voice": "<exactly one of \"own_voice\" or \"not_own_voice\">", "relativism": "<exactly one of \"1\" or \"0\">"}
