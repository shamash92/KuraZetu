import Animated, {
    Easing,
    useAnimatedStyle,
    useReducedMotion,
    useSharedValue,
    withRepeat,
    withTiming,
} from "react-native-reanimated";
import React, {useEffect} from "react";
import {StyleSheet, View} from "react-native";
import Svg, {
    Circle,
    Defs,
    Ellipse,
    G,
    Path,
    Pattern,
    Rect,
    Text as SvgText,
} from "react-native-svg";

import {perk} from "@/app/_utils/colors";

const VIEW_BOX = "272 -84 356 452";
const MIRROR = "translate(900 0) scale(-1 1)";
const HEAD_TILT = "rotate(-3 450 160)";
const SWING_DEGREES = 3;

const ink = {
    fill: perk.ink,
    stroke: perk.ink,
    strokeLinecap: "round",
    strokeLinejoin: "round",
    strokeWidth: 5,
} as const;

/**
 * A rabbit wearing an agent card on a lanyard. Party symbols include many
 * animals, so check the registrar's list before changing the character.
 */
export function AgentMascot() {
    const reducedMotion = useReducedMotion();
    const swing = useSharedValue(0);

    useEffect(() => {
        if (reducedMotion) return;
        swing.value = -SWING_DEGREES;
        swing.value = withRepeat(
            withTiming(SWING_DEGREES, {
                duration: 1500,
                easing: Easing.inOut(Easing.ease),
            }),
            -1,
            true,
        );
    }, [swing, reducedMotion]);

    const swinging = useAnimatedStyle(() => ({
        transform: [{rotate: `${swing.value}deg`}],
    }));

    return (
        <View
            accessibilityElementsHidden
            importantForAccessibility="no-hide-descendants"
            style={styles.scene}
        >
            <Svg height="100%" viewBox={VIEW_BOX} width="100%">
                <Defs>
                    <Pattern
                        height={6}
                        id="mascot-dots"
                        patternUnits="userSpaceOnUse"
                        width={6}
                    >
                        <Circle cx={2} cy={2} fill={perk.ink} r={1.15} />
                    </Pattern>
                </Defs>
                <G {...ink}>
                    <Ellipse cx={450} cy={355} rx={128} ry={9} stroke="none" />
                    <Leg />
                    <G transform={MIRROR}>
                        <Leg />
                    </G>
                    <Ears />
                    <Body />
                    <Path
                        d="M420 150L450 204L480 150"
                        fill="none"
                        strokeWidth={15}
                    />
                    <Path
                        d="M420 150L450 204L480 150"
                        fill="none"
                        stroke={perk.periwinkle}
                        strokeWidth={6}
                    />
                    <Head />
                </G>
            </Svg>
            <Animated.View style={[StyleSheet.absoluteFill, styles.card, swinging]}>
                <Svg height="100%" viewBox={VIEW_BOX} width="100%">
                    <Card />
                </Svg>
            </Animated.View>
        </View>
    );
}

function Leg() {
    return (
        <>
            <Path d="M421 288Q424 315 407 333" fill="none" strokeWidth={16} />
            <G strokeWidth={4} transform="translate(10 0)">
                <Path
                    d="M377 318Q389 306 411 323L406 350Q381 360 345 349C339 330 354 315 377 318Z"
                    fill={perk.card}
                />
                <Path
                    d="M344 343Q363 349 407 342L408 354Q362 362 341 352Z"
                    fill={perk.lime}
                />
                <Path d="M374 318L368 326M385 319 379 328" fill="none" />
            </G>
        </>
    );
}

function Ears() {
    return (
        <G transform={HEAD_TILT}>
            <Path
                d="M414 52C386 18 376-50 402-68C430-72 444-14 444 42Z"
                fill={perk.card}
            />
            <Path
                d="M418 26C402 0 396-34 405-48C420-44 430-10 431 22Z"
                fill={perk.coral}
                stroke="none"
            />
            <Path
                d="M458 42C454 2 464-34 484-47L511-22C510 8 500 32 486 52Z"
                fill={perk.card}
            />
            <Path
                d="M469 24C467 2 473-16 483-26L499-14C497 4 490 16 481 28Z"
                fill={perk.coral}
                stroke="none"
            />
            <Path
                d="M481-44C500-68 548-58 563-26Q568-13 555-11C530-8 500-17 481-44Z"
                fill={perk.card}
            />
        </G>
    );
}

/** The shirt, the waving arm and the hand on the hip. */
function Body() {
    return (
        <>
            <Path d="M400 196Q344 236 322 158" fill="none" strokeWidth={13} />
            <G strokeWidth={4} transform="translate(321 160) rotate(-14)">
                <Path
                    d="M-12-2C-28-8-42-25-36-32Q-31-38-20-28C-36-53-23-60-12-45L-4-32C-9-63 6-64 9-43L12-26C26-44 37-32 23-18L12-2Z"
                    fill={perk.card}
                />
                <Path
                    d="M-15-7Q0-12 15-7Q21-4 15 4Q0 9-15 4Q-21 0-15-7Z"
                    fill={perk.card}
                />
                <Path d="M12-26Q-1-25-3-17" fill="none" strokeWidth={3} />
            </G>
            <Path
                d="M500 194Q572 214 562 246Q556 268 530 268"
                fill="none"
                strokeWidth={13}
            />
            <Path
                d="M412 164Q450 154 488 164Q514 190 518 240L521 284Q521 293 511 295Q450 307 389 295Q379 293 379 284L382 240Q386 190 412 164Z"
                fill={perk.lime}
            />
            <Path
                d="M490 172Q511 198 515 240L518 284Q518 290 510 292L490 295Q500 230 480 172Z"
                fill="url(#mascot-dots)"
                stroke="none"
            />
            <G strokeWidth={4}>
                <Path
                    d="M534 256C518 248 500 254 498 264C492 268 494 278 501 280C504 290 522 290 534 280Z"
                    fill={perk.card}
                />
                <Path d="M498 265H512M501 280H514" fill="none" strokeWidth={3} />
                <Rect
                    fill={perk.card}
                    height={30}
                    rx={5}
                    width={12}
                    x={530}
                    y={253}
                />
            </G>
        </>
    );
}

function Head() {
    return (
        <G strokeWidth={4} transform={HEAD_TILT}>
            <Path
                d="M450 36C496 36 524 64 526 102C528 142 494 160 450 160C406 160 372 142 374 102C376 64 404 36 450 36Z"
                fill={perk.card}
                strokeWidth={5}
            />
            <Path d="M412 62q9-11 22-7m32 0q13-4 22 7" fill="none" />
            <Ellipse cx={431} cy={92} fill={perk.card} rx={18} ry={24} />
            <Ellipse cx={469} cy={92} fill={perk.card} rx={18} ry={24} />
            <G stroke="none">
                <Ellipse cx={435} cy={94} rx={8} ry={14} />
                <Ellipse cx={465} cy={94} rx={8} ry={14} />
                <Circle cx={438} cy={88} fill={perk.card} r={3} />
                <Circle cx={468} cy={88} fill={perk.card} r={3} />
            </G>
            <Path d="M424 126Q450 134 476 126Q473 150 450 150Q427 150 424 126Z" />
            <Path
                d="M441 129.5V139H459V129.5M450 130V139"
                fill={perk.card}
                strokeWidth={2.5}
            />
            <Ellipse cx={450} cy={116} fill={perk.coral} rx={9} ry={6.5} />
            <Path
                d="M392 118h9m98 0h9"
                fill="none"
                stroke={perk.coral}
                strokeWidth={10}
            />
        </G>
    );
}

function Card() {
    return (
        <G {...ink} transform="rotate(-5 450 206)">
            <Rect
                fill={perk.card}
                height={76}
                rx={9}
                width={70}
                x={415}
                y={212}
            />
            <Rect height={18} rx={4} width={18} x={441} y={201} />
            <Rect
                fill={perk.periwinkle}
                height={34}
                rx={5}
                strokeWidth={3}
                width={36}
                x={432}
                y={226}
            />
            <G fill={perk.card} strokeWidth={2.5}>
                <Ellipse cx={445} cy={237} rx={3} ry={7} />
                <Ellipse cx={455} cy={237} rx={3} ry={7} />
                <Ellipse cx={450} cy={249} rx={10} ry={8} />
            </G>
            <Circle cx={446.5} cy={248} r={1.6} stroke="none" />
            <Circle cx={453.5} cy={248} r={1.6} stroke="none" />
            <SvgText
                fill={perk.ink}
                fontFamily="PublicSans-ExtraBold"
                fontSize={16}
                stroke="none"
                textAnchor="middle"
                x={450}
                y={279}
            >
                AGENT
            </SvgText>
        </G>
    );
}

const styles = StyleSheet.create({
    scene: {
        width: "100%",
        maxWidth: 270,
        aspectRatio: 356 / 452,
        alignSelf: "center",
    },
    card: {
        // The bottom of the strap, so the card swings from its clip.
        transformOrigin: "50% 63.5%",
    },
});
