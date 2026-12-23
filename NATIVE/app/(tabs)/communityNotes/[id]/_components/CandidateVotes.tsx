import {Pressable, StyleSheet, Text, View} from "react-native";
import React, {useState} from "react";

import {IPollingStationResult} from "@/app/types";
import {perk} from "@/app/_utils/colors";
import {toTitleCase} from "@/app/_utils/toTitleCase";

const TOP_COUNT = 3;

/**
 * A tally's leading candidates, with the rest one tap away. The full list
 * adds each candidate's share of the valid votes as a bar.
 */
export function CandidateVotes({results}: {results: Array<IPollingStationResult>}) {
    const [showAll, setShowAll] = useState(false);

    const sorted = [...results].sort((a, b) => b.votes - a.votes);
    const totalVotes = results.reduce((sum, row) => sum + row.votes, 0);

    // A tie for the last place keeps every tied candidate, so order hides no one.
    const cutoff = sorted[TOP_COUNT - 1]?.votes ?? 0;
    const top = sorted.filter((row) => row.votes > 0 && row.votes >= cutoff);
    const canFold = sorted.length > TOP_COUNT && top.length < sorted.length;
    const full = showAll || !canFold;

    return (
        <View style={styles.list}>
            {(full ? sorted : top).map(({candidate, votes}) => {
                const name = toTitleCase(
                    [candidate.first_name, candidate.last_name, candidate.surname]
                        .filter(Boolean)
                        .join(" "),
                );
                const share =
                    full && votes > 0
                        ? `${((votes / totalVotes) * 100).toFixed(1)}%`
                        : null;

                return (
                    <View
                        key={candidate.id}
                        accessible
                        accessibilityLabel={[
                            name,
                            candidate.party,
                            `${votes.toLocaleString()} votes`,
                            share,
                        ]
                            .filter(Boolean)
                            .join(", ")}
                    >
                        <View style={styles.row}>
                            <View style={styles.candidate}>
                                <Text style={styles.name}>{name}</Text>
                                <Text style={styles.detail}>{candidate.party}</Text>
                            </View>
                            <View style={styles.figures}>
                                <Text style={styles.votes}>
                                    {votes.toLocaleString()}
                                </Text>
                                {share ? (
                                    <Text style={styles.detail}>{share}</Text>
                                ) : null}
                            </View>
                        </View>
                        {share ? (
                            <View style={styles.track}>
                                <View
                                    style={[
                                        styles.bar,
                                        {width: `${(votes / totalVotes) * 100}%`},
                                    ]}
                                />
                            </View>
                        ) : null}
                    </View>
                );
            })}

            {canFold ? (
                <Pressable
                    style={({pressed}) => [styles.toggle, pressed && styles.togglePressed]}
                    onPress={() => setShowAll((value) => !value)}
                    accessibilityRole="button"
                    accessibilityState={{expanded: showAll}}
                >
                    <Text style={styles.toggleLabel}>
                        {showAll ? "Show fewer" : `See all ${sorted.length} candidates`}
                    </Text>
                </Pressable>
            ) : null}
        </View>
    );
}

const styles = StyleSheet.create({
    list: {
        gap: 20,
    },
    row: {
        flexDirection: "row",
        alignItems: "center",
        gap: 12,
    },
    candidate: {
        flex: 1,
    },
    name: {
        fontSize: 18,
        lineHeight: 23,
        fontWeight: "700",
        letterSpacing: -0.2,
        color: perk.ink,
    },
    detail: {
        fontSize: 15,
        lineHeight: 20,
        color: perk.mute,
        fontVariant: ["tabular-nums"],
    },
    figures: {
        alignItems: "flex-end",
    },
    votes: {
        fontSize: 28,
        lineHeight: 32,
        fontWeight: "800",
        letterSpacing: -0.8,
        color: perk.ink,
        fontVariant: ["tabular-nums"],
    },
    track: {
        height: 8,
        marginTop: 7,
        borderRadius: 4,
        overflow: "hidden",
        backgroundColor: perk.paperDeep,
    },
    bar: {
        height: "100%",
        borderRadius: 4,
        backgroundColor: perk.ink,
    },
    toggle: {
        minHeight: 48,
        borderRadius: 24,
        paddingHorizontal: 20,
        alignItems: "center",
        justifyContent: "center",
        backgroundColor: perk.surface,
    },
    togglePressed: {
        backgroundColor: perk.paperVivid,
    },
    toggleLabel: {
        fontSize: 16,
        fontWeight: "700",
        color: perk.ink,
    },
});
