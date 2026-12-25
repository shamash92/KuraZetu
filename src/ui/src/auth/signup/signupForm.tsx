import "../../landing-pages/landing.css";
import "./auth.css";

import {Controller, useForm} from "react-hook-form";
import {useEffect, useRef} from "react";
import {useNavigate, useParams} from "react-router-dom";

import {getCsrfToken} from "@/src/api/csrf";
import {useMutation} from "@tanstack/react-query";
import {z} from "zod";
import {zodResolver} from "@hookform/resolvers/zod";

import {SIGNUP_COMPLETION_URL} from "../../api/apiUrls";
import {clearSignupFlow} from "./useSignupFlow";
import {useSignupVerificationSession} from "./SignupVerificationSession";

// A /u literal does not compile while TypeScript targets ES5.
const HAS_LETTER = new RegExp("\\p{L}", "u");
const NAME_NEEDS_LETTER = "Enter a name with at least one letter";

const formSchema = z
    .object({
        first_name: z
            .string()
            .min(2, "First name is required, min 2 characters")
            .max(20)
            .regex(HAS_LETTER, NAME_NEEDS_LETTER),
        last_name: z
            .string()
            .min(2, "Last name is required, min 2 characters")
            .max(20)
            .regex(HAS_LETTER, NAME_NEEDS_LETTER),
        gender: z.enum(["M", "F"], {
            required_error: "Please select a gender",
        }),
        age: z
            .number({
                invalid_type_error: "Age must be a number",
            })
            .min(18, "You must be at least 18 years old to register")
            .max(100, "Are you sure you are this old and using a smartphone?")
            .optional(),
        password: z.string().min(8, "Password must be at least 8 characters long"),
        confirm_password: z
            .string()
            .min(8, "Password confirmation must be at least 8 characters long"),
        accepted_terms: z.boolean().refine((value) => value, {
            message: "Accept the terms to continue",
        }),
    })
    .refine((data) => data.password === data.confirm_password, {
        message: "Passwords do not match",
        path: ["confirm_password"],
    });

type FormValues = z.infer<typeof formSchema>;

/** Thrown for a 200 reply with an `error` key, so `onError` can read it. */
interface SignupFailure extends Error {
    detail?: unknown;
}

interface SignupSuccess {
    message?: string;
}

export default function SignupForm() {
    const navigate = useNavigate();
    const {wardCode, pollingCenterCode} = useParams();
    const {clearVerificationTicket, verificationTicket} = useSignupVerificationSession();
    const hasRegistered = useRef(false);

    const csrfToken = getCsrfToken();

    const form = useForm<FormValues>({
        resolver: zodResolver(formSchema),
        defaultValues: {
            first_name: "",
            last_name: "",
            age: undefined,
            password: "",
            confirm_password: "",
            accepted_terms: false,
        },
    });

    const signupMutation = useMutation({
        mutationFn: async (values: FormValues): Promise<SignupSuccess> => {
            const response = await fetch(SIGNUP_COMPLETION_URL, {
                method: "POST",
                credentials: "same-origin",
                headers: {
                    Accept: "application/json",
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfToken,
                },
                body: JSON.stringify({
                    ...values,
                    role: "voter",
                    verification_ticket: verificationTicket,
                    ward_code: wardCode,
                    polling_center: pollingCenterCode,
                }),
            });

            const data = await response.json().catch(() => null);

            if (!response.ok) {
                // "Ward not found" is the one failure the API reports with a
                // status rather than a 200 body, and it carries no `details`.
                throw Object.assign(
                    new Error(String(data?.error ?? "Could not complete registration")),
                    {detail: data?.details ?? data?.error},
                ) as SignupFailure;
            }

            if (data?.error) {
                // "Polling center not found" is shown as-is; anything else
                // carries per-field messages under `details`.
                throw Object.assign(new Error(String(data.error)), {
                    detail:
                        data.error === "Polling center not found"
                            ? data.error
                            : data.details,
                }) as SignupFailure;
            }

            return data;
        },

        onSuccess: (data) => {
            if (data?.message !== "User signup successful") return;

            // Clearing the ticket below empties the state this screen's own
            // guard watches. Without this the guard reads the cleared ticket as
            // "never verified", sends the new account back to the code screen,
            // and the cleared ladder bounces it on to the start of signup.
            hasRegistered.current = true;

            // The ladder has served its purpose; leaving it saved would drop a
            // returning visitor back onto the summary of an account they have
            // already created.
            clearSignupFlow();
            clearVerificationTicket();

            // The success page renders only for someone arriving from here;
            // without this it also renders for anyone who opens the URL
            // directly.
            navigate("/ui/signup/accounts/registration-success/", {
                state: {justRegistered: true},
            });
        },
    });

    useEffect(() => {
        if (hasRegistered.current) return;
        if (!verificationTicket && wardCode && pollingCenterCode) {
            navigate(`/ui/signup/verify/${wardCode}/${pollingCenterCode}/`, {
                replace: true,
            });
        }
    }, [navigate, pollingCenterCode, verificationTicket, wardCode]);

    // What the markup below reads: a plain string for whole-form problems, or
    // the per-field object the API returns under `details`.
    const failure = signupMutation.error as SignupFailure | null;
    const error = failure ? (failure.detail ?? failure.message) : null;
    const submitting = signupMutation.isPending;

    function onSubmit(data: FormValues) {
        signupMutation.mutate(data);
    }

    // Strict gate: every required field must be valid before Register enables.
    // Age is the only optional field.
    const firstName = form.watch("first_name");
    const lastName = form.watch("last_name");
    const gender = form.watch("gender");
    const password = form.watch("password");
    const confirmPassword = form.watch("confirm_password");
    const acceptedTerms = form.watch("accepted_terms");

    const isFormIncomplete =
        submitting ||
        !firstName ||
        firstName.length < 2 ||
        !lastName ||
        lastName.length < 2 ||
        gender === undefined ||
        !password ||
        password.length < 8 ||
        !confirmPassword ||
        password !== confirmPassword ||
        !acceptedTerms;

    const {
        register,
        handleSubmit,
        formState: {errors},
    } = form;

    if (!verificationTicket) return null;

    return (
        <div className="kz-auth">
            <div className="register">
                <h2>Create an Account</h2>
                <p className="lede">
                    Your phone is confirmed. Finish setting up your Kura Zetu account.
                </p>

                {/* Error alert for polling center / ward not found */}
                {error &&
                    typeof error === "string" &&
                    (error.includes("Polling center not found") ||
                        error.includes("Ward not found")) && (
                        <div className="alert">
                            <strong>{error}</strong>
                            <p style={{margin: "6px 0 0", fontSize: "13px"}}>
                                This could be as a result of copy pasting a link, start
                                the registration and selecting the correct station
                            </p>
                        </div>
                    )}
                {error &&
                    typeof error === "string" &&
                    !error.includes("Polling center not found") &&
                    !error.includes("Ward not found") && (
                        <p className="otp-error" role="alert">
                            {error}
                        </p>
                    )}

                <form onSubmit={handleSubmit(onSubmit)}>
                    {/* First + Last Name */}
                    <div className="field-2">
                        <div className="field">
                            <span className="label">First Name</span>
                            <input
                                className="inp"
                                placeholder=""
                                maxLength={20}
                                {...register("first_name")}
                            />
                            {errors.first_name && (
                                <span
                                    style={{
                                        fontStyle: "italic",
                                        color: "var(--red)",
                                        fontSize: "12px",
                                    }}
                                >
                                    {errors.first_name.message}
                                </span>
                            )}
                            {error &&
                                (error as unknown as Record<string, string>)[
                                    "first_name"
                                ] && (
                                    <p
                                        style={{
                                            fontSize: "13px",
                                            color: "var(--red)",
                                            margin: 0,
                                        }}
                                    >
                                        {
                                            (
                                                error as unknown as Record<
                                                    string,
                                                    string
                                                >
                                            )["first_name"]
                                        }
                                    </p>
                                )}
                        </div>

                        <div className="field">
                            <span className="label">Last Name</span>
                            <input
                                className="inp"
                                placeholder=""
                                maxLength={20}
                                {...register("last_name")}
                            />
                            {errors.last_name && (
                                <span
                                    style={{
                                        fontStyle: "italic",
                                        color: "var(--red)",
                                        fontSize: "12px",
                                    }}
                                >
                                    {errors.last_name.message}
                                </span>
                            )}
                            {error &&
                                (error as unknown as Record<string, string>)[
                                    "last_name"
                                ] && (
                                    <p
                                        style={{
                                            fontSize: "13px",
                                            color: "var(--red)",
                                            margin: 0,
                                        }}
                                    >
                                        {
                                            (
                                                error as unknown as Record<
                                                    string,
                                                    string
                                                >
                                            )["last_name"]
                                        }
                                    </p>
                                )}
                        </div>
                    </div>

                    {/* Gender + Age */}
                    <div className="field-2">
                        <div className="field">
                            <span className="label">Gender</span>
                            <div className="sel-wrap">
                                <Controller
                                    control={form.control}
                                    name="gender"
                                    render={({field}) => (
                                        <select
                                            className="sel"
                                            value={field.value ?? ""}
                                            onChange={(e) =>
                                                field.onChange(e.target.value)
                                            }
                                        >
                                            <option value="" disabled>
                                                Select
                                            </option>
                                            <option value="M">Male</option>
                                            <option value="F">Female</option>
                                        </select>
                                    )}
                                />
                                <svg
                                    viewBox="0 0 24 24"
                                    fill="none"
                                    stroke="currentColor"
                                    strokeWidth="2.4"
                                    strokeLinecap="round"
                                >
                                    <path d="M6 9l6 6 6-6" />
                                </svg>
                            </div>
                            {errors.gender && (
                                <span
                                    style={{
                                        fontStyle: "italic",
                                        color: "var(--red)",
                                        fontSize: "12px",
                                    }}
                                >
                                    {errors.gender.message}
                                </span>
                            )}
                        </div>

                        <div className="field">
                            <span className="label">Age</span>
                            <input
                                className="inp"
                                type="number"
                                placeholder="18"
                                {...register("age", {
                                    setValueAs: (v) =>
                                        v === "" ? undefined : Number.parseInt(v),
                                })}
                            />
                            <span className="help">Must be 18 or older</span>
                            {errors.age && (
                                <span
                                    style={{
                                        fontStyle: "italic",
                                        color: "var(--red)",
                                        fontSize: "12px",
                                    }}
                                >
                                    {errors.age.message}
                                </span>
                            )}
                        </div>
                    </div>

                    {/* Password + Confirm Password */}
                    <div className="field-2">
                        <div className="field">
                            <span className="label">Password</span>
                            <input
                                className="inp"
                                type="password"
                                placeholder="Enter password"
                                {...register("password")}
                            />
                            {errors.password && (
                                <span
                                    style={{
                                        fontStyle: "italic",
                                        color: "var(--red)",
                                        fontSize: "12px",
                                    }}
                                >
                                    {errors.password.message}
                                </span>
                            )}
                        </div>

                        <div className="field">
                            <span className="label">Confirm Password</span>
                            <input
                                className="inp"
                                type="password"
                                placeholder="Confirm password"
                                {...register("confirm_password")}
                            />
                            {errors.confirm_password && (
                                <span
                                    style={{
                                        fontStyle: "italic",
                                        color: "var(--red)",
                                        fontSize: "12px",
                                    }}
                                >
                                    {errors.confirm_password.message}
                                </span>
                            )}
                        </div>
                    </div>

                    <label className="terms-check">
                        <input type="checkbox" {...register("accepted_terms")} />
                        <span>
                            I am 18 or older and accept the{" "}
                            <a href="/legal/terms/" target="_blank" rel="noopener noreferrer">
                                Terms of use
                            </a>{" "}
                            and{" "}
                            <a href="/legal/privacy/" target="_blank" rel="noopener noreferrer">
                                Privacy policy
                            </a>
                        </span>
                    </label>

                    {/* Submit */}
                    <button
                        className="submit"
                        type="submit"
                        disabled={isFormIncomplete}
                    >
                        {submitting ? "Registering…" : "Register"}
                        <svg
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            strokeWidth="2.4"
                            strokeLinecap="round"
                        >
                            <path d="M5 12h14M13 6l6 6-6 6" />
                        </svg>
                    </button>

                    {/* Abandon the flow: drop the saved ladder so a return
                        visit starts fresh, then leave for the home page. */}
                    <button
                        className="cancel"
                        type="button"
                        disabled={submitting}
                        onClick={() => {
                            clearSignupFlow();
                            clearVerificationTicket();
                            window.location.assign("/");
                        }}
                    >
                        Cancel
                    </button>

                </form>
            </div>
        </div>
    );
}
