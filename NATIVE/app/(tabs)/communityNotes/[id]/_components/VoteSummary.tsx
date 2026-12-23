import {StyleSheet, Text, View} from "react-native";

import React from "react";
import {perk} from "@/app/_utils/colors";

/** The votes on a tally added up to the total cast, with the turnout. */
export function VoteSummary({
    totalValidVotes,
    rejectedVotes,
    disputedVotes,
    registeredVoters,
}: {
    totalValidVotes: number;
    rejectedVotes: number;
    disputedVotes: number;
    /** 0 when not known, which leaves the turnout out. */
    registeredVoters: number;
}) {
    const totalVotesCast = totalValidVotes + rejectedVotes + disputedVotes;

    return (
        <View>
            <Text style={styles.title} accessibilityRole="header">
                Vote summary
            </Text>

            {[
                {label: "Valid", votes: totalValidVotes},
                {label: "Rejected", votes: rejectedVotes},
                {label: "Disputed", votes: disputedVotes},
            ].map(({label, votes}) => (
                <View key={label} style={styles.line} accessible>
                    <Text style={styles.label}>{label}</Text>
                    <Text style={styles.value}>{votes.toLocaleString()}</Text>
                </View>
            ))}

            <View style={[styles.line, styles.total]} accessible>
                <Text style={[styles.label, styles.totalLabel]}>Total votes cast</Text>
                <Text style={styles.totalValue}>{totalVotesCast.toLocaleString()}</Text>
            </View>

            {registeredVoters > 0 ? (
                <Text style={styles.turnout}>
                    {((totalVotesCast / registeredVoters) * 100).toFixed(1)}% of{" "}
                    {registeredVoters.toLocaleString()} registered voters
                </Text>
            ) : null}
        </View>
    );
}

const styles = StyleSheet.create({
    title: {
        marginBottom: 8,
        fontSize: 22,
        lineHeight: 27,
        fontWeight: "800",
        letterSpacing: -0.4,
        color: perk.ink,
    },
    line: {
        flexDirection: "row",
        alignItems: "center",
        justifyContent: "space-between",
        gap: 12,
        paddingVertical: 6,
    },
    label: {
        flexShrink: 1,
        fontSize: 17,
        lineHeight: 24,
        color: perk.ink,
    },
    value: {
        fontSize: 20,
        lineHeight: 24,
        fontWeight: "700",
        color: perk.ink,
        fontVariant: ["tabular-nums"],
    },
    total: {
        marginTop: 8,
        paddingTop: 10,
        borderTopWidth: 1.5,
        borderTopColor: perk.ink,
    },
    totalLabel: {
        fontWeight: "700",
    },
    totalValue: {
        fontSize: 32,
        lineHeight: 38,
        fontWeight: "800",
        letterSpacing: -0.9,
        color: perk.ink,
        fontVariant: ["tabular-nums"],
    },
    turnout: {
        fontSize: 16,
        lineHeight: 22,
        color: perk.mute,
        fontVariant: ["tabular-nums"],
    },
});
