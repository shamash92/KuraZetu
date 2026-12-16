import {getSliceColors, OTHER_SLICE_COLOR} from ".";

function candidate(fullName: string, party_color: string, totalVotes: number) {
    return {fullName, party_color, totalVotes};
}

test("tells apart candidates who share a party colour, whatever their rank", () => {
    const names = "ABCDEFGHIJ".split("");
    const before = names.map((name, i) => candidate(name, "#000000", 100 - i));
    const colors = getSliceColors([...before, candidate("K", "#123456", 1)]);

    // Eight hues, then everyone else is grey; a colour of one's own is kept.
    expect(new Set(colors.slice(0, 8)).size).toBe(8);
    expect(colors.slice(8, 10)).toEqual([OTHER_SLICE_COLOR, OTHER_SLICE_COLOR]);
    expect(colors[10]).toBe("#123456");

    const [first, second] = getSliceColors([before[1], before[0], ...before.slice(2)]);
    expect([second, first]).toEqual(colors.slice(0, 2));
});
