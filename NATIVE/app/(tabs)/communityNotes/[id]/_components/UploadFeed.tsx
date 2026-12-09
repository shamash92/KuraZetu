import {
    ActivityIndicator,
    Alert,
    FlatList,
    Pressable,
    StyleSheet,
    Text,
    View,
} from "react-native";
import {Check, ChevronUp, MessageCircle, ThumbsUp} from "lucide-react-native";
import {LinearGradient} from "expo-linear-gradient";
import React, {useState} from "react";

import {StationUpload, StationUploadList} from "./StationUploads";
import {ZoomableImage} from "./ZoomableImage";
import {perk} from "@/app/_utils/colors";

const AGENT_UPLOADED = "agent_uploaded";

/**
 * Every uploaded form of this station and race, one full-height page each,
 * swiped up and down. Each page says who uploaded it, when, and the checks
 * it passed; the person may agree with the form shown or disagree.
 */
export function UploadFeed({
    list,
    token,
    bottomOffset,
    bare,
    onToggleBare,
    onAgree,
    onDisagree,
}: {
    list: StationUploadList;
    token: string;
    /** Distance from the bottom edge to the buttons, clearing the tab bar. */
    bottomOffset: number;
    /** Only the photo shows; a tap on it switches. */
    bare: boolean;
    onToggleBare: () => void;
    onAgree: (uploadId: string) => void;
    onDisagree: () => void;
}) {
    const [height, setHeight] = useState(0);
    const [page, setPage] = useState(0);
    const current = list.uploads[Math.min(page, list.uploads.length - 1)];
    const mayAgree = !!current && !current.mine && current.may_agree;
    const hasOwn = list.uploads.some((upload) => upload.mine);
    const uploadedAlready =
        "You uploaded a form for this station, so you cannot add another upload here.";
    const whyNotAgree = hasOwn
        ? uploadedAlready
        : current?.agrees_with
          ? "This upload agrees with another form. Agree with that form instead."
          : "Only party agents can agree with an upload.";

    return (
        <View
            style={styles.wrapper}
            onLayout={(event) => setHeight(event.nativeEvent.layout.height)}
        >
            {height > 0 ? (
                <FlatList
                    data={list.uploads}
                    keyExtractor={(upload) => upload.id}
                    pagingEnabled
                    showsVerticalScrollIndicator={false}
                    getItemLayout={(_, index) => ({
                        length: height,
                        offset: height * index,
                        index,
                    })}
                    onMomentumScrollEnd={(event) =>
                        setPage(Math.round(event.nativeEvent.contentOffset.y / height))
                    }
                    renderItem={({item, index}) => (
                        <Page
                            upload={item}
                            token={token}
                            height={height}
                            bottomOffset={bottomOffset}
                            position={`Form ${index + 1} of ${list.uploads.length}`}
                            hasNext={index < list.uploads.length - 1}
                            bare={bare}
                            onTap={onToggleBare}
                        />
                    )}
                />
            ) : null}
            {/* Shown on others' forms, so the page reads as a feed; greyed when not allowed. */}
            <View
                style={[
                    styles.actions,
                    {bottom: bottomOffset},
                    (bare || current?.mine) && styles.hidden,
                ]}
                pointerEvents={bare || current?.mine ? "none" : "auto"}
            >
                <Action
                    label="Agree"
                    enabled={mayAgree}
                    onPress={() => onAgree(current.id)}
                    whyNot={whyNotAgree}
                    style={styles.agree}
                >
                    <ThumbsUp size={20} color={mayAgree ? perk.limeInk : perk.mute} />
                </Action>
                <Action
                    label="Disagree"
                    enabled={list.may_disagree}
                    onPress={onDisagree}
                    whyNot={uploadedAlready}
                    style={styles.disagree}
                >
                    <MessageCircle
                        size={20}
                        color={list.may_disagree ? perk.paper : perk.mute}
                    />
                </Action>
            </View>
        </View>
    );
}

function Page({
    upload,
    token,
    height,
    bottomOffset,
    position,
    hasNext,
    bare,
    onTap,
}: {
    upload: StationUpload;
    token: string;
    height: number;
    bottomOffset: number;
    position: string;
    hasNext: boolean;
    bare: boolean;
    onTap: () => void;
}) {
    const [photoState, setPhotoState] = useState<"loading" | "loaded" | "failed">(
        "loading",
    );
    const headers = {Authorization: `Bearer ${token}`};
    const agent = upload.tags.some((tag) => tag.code === AGENT_UPLOADED);
    const uploader = upload.mine
        ? "Your upload"
        : [upload.uploader ?? "Deleted account", agent ? "Party agent" : null]
              .filter(Boolean)
              .join(" · ");
    const checks = upload.tags.filter((tag) => tag.code !== AGENT_UPLOADED);

    return (
        <View style={[styles.page, {height}]}>
            {photoState === "loading" ? (
                <ActivityIndicator
                    style={StyleSheet.absoluteFill}
                    size="large"
                    color={perk.paper}
                    accessibilityLabel="Loading the photo"
                />
            ) : null}
            {photoState === "failed" ? (
                <Text style={styles.photoFailed}>Could not load the photo.</Text>
            ) : null}
            <ZoomableImage
                uri={upload.mine ? upload.photo_preview : upload.photo}
                fullUri={upload.mine ? upload.photo_full : undefined}
                headers={headers}
                onLoad={() => setPhotoState("loaded")}
                onError={() => setPhotoState("failed")}
                swipeable
                onTap={onTap}
                alignTop
            />
            <LinearGradient
                colors={[`${perk.ink}00`, `${perk.ink}d9`]}
                style={[styles.scrim, bare && styles.hidden]}
                pointerEvents="none"
            />
            <View
                style={[styles.details, {bottom: bottomOffset}, bare && styles.hidden]}
                pointerEvents="none"
            >
                <Text style={styles.uploader}>{uploader}</Text>
                <Text style={styles.meta}>
                    {formatTime(upload.created_at)} · {position}
                </Text>
                {checks.length > 0 ? (
                    <View style={styles.checks}>
                        {checks.map((tag) => (
                            <View key={tag.code} style={styles.check}>
                                <Check size={13} color={perk.lime} strokeWidth={3} />
                                <Text style={styles.checkText}>{tag.label}</Text>
                            </View>
                        ))}
                    </View>
                ) : null}
                {hasNext ? (
                    <View style={styles.check}>
                        <ChevronUp size={13} color={perk.paper} strokeWidth={3} />
                        <Text style={styles.checkText}>Swipe up for the next form</Text>
                    </View>
                ) : null}
            </View>
        </View>
    );
}

function Action({
    label,
    enabled,
    onPress,
    whyNot,
    style,
    children,
}: {
    label: string;
    enabled: boolean;
    onPress: () => void;
    /** Shown when a greyed button is tapped. */
    whyNot: string;
    style: object;
    children: React.ReactNode;
}) {
    return (
        <Pressable
            onPress={enabled ? onPress : () => Alert.alert(`Cannot ${label.toLowerCase()}`, whyNot)}
            accessibilityRole="button"
            accessibilityLabel={label}
            accessibilityHint={enabled ? undefined : whyNot}
            style={({pressed}) => [styles.action, pressed && styles.pressed]}
        >
            <View style={[styles.actionCircle, enabled ? style : styles.off]}>
                {children}
            </View>
            <Text style={[styles.actionLabel, !enabled && styles.offLabel]}>
                {label}
            </Text>
        </Pressable>
    );
}

function formatTime(value: string) {
    return new Date(value).toLocaleString("en-KE", {
        day: "numeric",
        month: "short",
        hour: "2-digit",
        minute: "2-digit",
    });
}

const ACTION_SIZE = 46;

const shadow = {
    textShadowColor: `${perk.ink}99`,
    textShadowOffset: {width: 0, height: 1},
    textShadowRadius: 3,
};

const styles = StyleSheet.create({
    wrapper: {
        flex: 1,
        backgroundColor: perk.ink,
    },
    page: {
        backgroundColor: perk.ink,
    },
    photoFailed: {
        position: "absolute",
        top: "45%",
        left: 0,
        right: 0,
        textAlign: "center",
        fontSize: 14,
        color: perk.paper,
    },
    scrim: {
        position: "absolute",
        left: 0,
        right: 0,
        bottom: 0,
        height: "40%",
    },
    details: {
        position: "absolute",
        left: 14,
        right: ACTION_SIZE + 36,
        gap: 3,
    },
    uploader: {
        fontSize: 15,
        fontWeight: "700",
        color: perk.paper,
        ...shadow,
    },
    meta: {
        fontSize: 13,
        color: perk.paper,
        ...shadow,
    },
    checks: {
        flexDirection: "row",
        flexWrap: "wrap",
        columnGap: 10,
        rowGap: 2,
        paddingTop: 2,
    },
    check: {
        flexDirection: "row",
        alignItems: "center",
        gap: 3,
    },
    checkText: {
        fontSize: 12,
        fontWeight: "600",
        color: perk.paper,
        ...shadow,
    },
    actions: {
        position: "absolute",
        right: 12,
        gap: 14,
        alignItems: "center",
    },
    action: {
        alignItems: "center",
        gap: 4,
    },
    actionCircle: {
        width: ACTION_SIZE,
        height: ACTION_SIZE,
        borderRadius: ACTION_SIZE / 2,
        justifyContent: "center",
        alignItems: "center",
    },
    agree: {
        backgroundColor: perk.lime,
    },
    disagree: {
        backgroundColor: perk.copper,
    },
    off: {
        backgroundColor: perk.surface,
    },
    actionLabel: {
        fontSize: 12,
        fontWeight: "600",
        color: perk.paper,
        ...shadow,
    },
    offLabel: {
        color: perk.mute2,
    },
    pressed: {
        transform: [{scale: 0.95}],
    },
    hidden: {
        opacity: 0,
    },
});
