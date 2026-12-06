import React, {useCallback, useRef, useState} from "react";
import {FlatList, Pressable, StyleSheet, Text, View, type ViewToken} from "react-native";
import {router, useIsFocused} from "expo-router";
import PagerView from "react-native-pager-view";
import {useSafeAreaInsets} from "react-native-safe-area-context";
import {Video} from "lucide-react-native";

import {CARD, INK, INK_SOFT, RED} from "@/app/_utils/colors";
import {windowHeight} from "@/app/_utils/device/screenDimensions";

import {LiveCard} from "./_components/LiveCard";
import {useDevChannel} from "./_hooks/useDevChannel";
import {AREA_TABS, SAMPLE_STREAMS, type AreaTab, type SampleStream} from "./_sampleData";

// Opens on the narrowest area, Station; the tabs run from County to Station.
const START_TAB = AREA_TABS.length - 1;
// Keeps the Go live button above the floating tab bar on every screen size.
const GO_LIVE_BOTTOM = windowHeight * 0.13;

export default function LiveScreen() {
    const insets = useSafeAreaInsets();
    const pager = useRef<PagerView>(null);
    const [tabIndex, setTabIndex] = useState(START_TAB);
    // Nothing plays while another bottom-bar tab is open.
    const focused = useIsFocused();
    // Every sample card plays the dev channel until the feed API exists.
    const channel = useDevChannel();
    const playbackUrl = channel?.playbackUrl ?? null;

    function goToTab(index: number) {
        setTabIndex(index);
        pager.current?.setPage(index);
    }

    return (
        <View style={styles.screen}>
            <PagerView
                ref={pager}
                style={styles.pager}
                initialPage={START_TAB}
                onPageSelected={(event) => setTabIndex(event.nativeEvent.position)}
            >
                {AREA_TABS.map((tab, index) => (
                    <View key={tab.key} style={styles.pager}>
                        <AreaFeed
                            area={tab.key}
                            playing={focused && index === tabIndex}
                            playbackUrl={playbackUrl}
                            onWiderTab={index > 0 ? () => goToTab(index - 1) : null}
                            widerLabel={index > 0 ? AREA_TABS[index - 1].label : null}
                        />
                    </View>
                ))}
            </PagerView>

            <View style={[styles.header, {paddingTop: insets.top + 8}]} pointerEvents="box-none">
                <View style={styles.tabs}>
                    {AREA_TABS.map((tab, index) => (
                        <Pressable
                            key={tab.key}
                            onPress={() => goToTab(index)}
                            accessibilityRole="tab"
                            accessibilityState={{selected: index === tabIndex}}
                            hitSlop={8}
                        >
                            <Text style={[styles.tabLabel, index === tabIndex && styles.tabLabelActive]}>
                                {tab.label}
                            </Text>
                            {index === tabIndex && <View style={styles.tabUnderline} />}
                        </Pressable>
                    ))}
                </View>
                <View style={styles.disclaimer}>
                    <Text style={styles.disclaimerText}>Citizen tally · Not IEBC</Text>
                </View>
            </View>

            {channel?.canStream && (
                <Pressable
                    style={styles.goLive}
                    onPress={() => router.push("/goLive")}
                    accessibilityRole="button"
                    accessibilityLabel="Go live"
                    hitSlop={8}
                >
                    <Video color={CARD} size={24} />
                </Pressable>
            )}
        </View>
    );
}

const VIEWABILITY = {itemVisiblePercentThreshold: 80};

function AreaFeed({
    area,
    playing,
    playbackUrl,
    onWiderTab,
    widerLabel,
}: {
    area: AreaTab;
    playing: boolean;
    playbackUrl: string | null;
    onWiderTab: (() => void) | null;
    widerLabel: string | null;
}) {
    const [pageHeight, setPageHeight] = useState(0);
    const streams = SAMPLE_STREAMS[area];
    const [activeId, setActiveId] = useState<string | null>(streams[0]?.id ?? null);

    // The card that fills the screen after a swipe is the one that plays.
    const onViewableItemsChanged = useCallback(
        ({viewableItems}: {viewableItems: Array<ViewToken<SampleStream>>}) => {
            if (viewableItems.length > 0) setActiveId(viewableItems[0].item.id);
        },
        [],
    );

    if (streams.length === 0) {
        return (
            <View style={styles.empty}>
                <Text style={styles.emptyTitle}>No one is live here</Text>
                {onWiderTab && widerLabel && (
                    <Pressable style={styles.emptyButton} onPress={onWiderTab}>
                        <Text style={styles.emptyButtonText}>See {widerLabel}</Text>
                    </Pressable>
                )}
            </View>
        );
    }

    return (
        <View style={styles.pager} onLayout={(event) => setPageHeight(event.nativeEvent.layout.height)}>
            {pageHeight > 0 && (
                <FlatList
                    data={streams}
                    keyExtractor={(stream) => stream.id}
                    renderItem={({item}) => (
                        <LiveCard
                            stream={item}
                            height={pageHeight}
                            active={playing && item.id === activeId}
                            playbackUrl={playbackUrl}
                        />
                    )}
                    onViewableItemsChanged={onViewableItemsChanged}
                    viewabilityConfig={VIEWABILITY}
                    pagingEnabled
                    showsVerticalScrollIndicator={false}
                    getItemLayout={(_, index) => ({length: pageHeight, offset: pageHeight * index, index})}
                />
            )}
        </View>
    );
}

const styles = StyleSheet.create({
    screen: {
        flex: 1,
        backgroundColor: INK,
    },
    pager: {
        flex: 1,
    },
    header: {
        position: "absolute",
        top: 0,
        left: 0,
        right: 0,
        paddingHorizontal: 16,
    },
    tabs: {
        flexDirection: "row",
        justifyContent: "center",
        gap: 18,
    },
    tabLabel: {
        color: "rgba(255,255,255,0.6)",
        fontFamily: "Inter-SemiBold",
        fontSize: 15,
        paddingVertical: 4,
    },
    tabLabelActive: {
        color: CARD,
    },
    tabUnderline: {
        alignSelf: "center",
        width: 20,
        height: 3,
        backgroundColor: CARD,
        borderRadius: 2,
    },
    goLive: {
        position: "absolute",
        right: 16,
        bottom: GO_LIVE_BOTTOM,
        width: 56,
        height: 56,
        borderRadius: 28,
        alignItems: "center",
        justifyContent: "center",
        backgroundColor: RED,
    },
    disclaimer: {
        alignSelf: "center",
        marginTop: 6,
    },
    disclaimerText: {
        color: "rgba(255,255,255,0.55)",
        fontFamily: "Inter-Regular",
        fontSize: 11,
    },
    empty: {
        flex: 1,
        alignItems: "center",
        justifyContent: "center",
        paddingHorizontal: 32,
        backgroundColor: INK_SOFT,
    },
    emptyTitle: {
        color: CARD,
        fontFamily: "Inter-SemiBold",
        fontSize: 17,
    },
    emptyButton: {
        marginTop: 16,
        backgroundColor: "rgba(255,255,255,0.12)",
        borderRadius: 999,
        paddingHorizontal: 18,
        paddingVertical: 10,
    },
    emptyButtonText: {
        color: CARD,
        fontFamily: "Inter-SemiBold",
        fontSize: 14,
    },
});
