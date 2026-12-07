import {gap} from "./tally";

test("the gap line says so when no station has reported", () => {
    expect(
        gap({
            candidates: [],
            votes: 0,
            reported: 0,
            stations: 561,
            disagreements: 0,
            leader_ids: [],
            status: "No results",
        }),
    ).toEqual({tone: "plain", text: "No stations have reported yet."});
});
