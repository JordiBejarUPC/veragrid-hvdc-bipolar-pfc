function run_pglib_matpower(phase, case_filter, rerun, step_control_trial, exclude_sad, results_directory, max_buses)
% Export canonical inputs or run the snapshot MATPOWER/MOST benchmarks.
%
% :param phase: "export" or "solve".
% :param case_filter: Optional case stem; empty selects all standard cases.
% :param rerun: Replace existing native checkpoints.
% :param step_control_trial: Use MIPS step control and 500 iterations in separate checkpoints.
% :param exclude_sad: Skip small-angle-difference cases when resuming.
% :param results_directory: Optional independent run directory with canonical inputs.
% :param max_buses: Exclusive bus-count limit; zero includes all sizes.
arguments
    phase (1, :) char
    case_filter (1, :) char = ''
    rerun (1, 1) logical = false
    step_control_trial (1, 1) logical = false
    exclude_sad (1, 1) logical = false
    results_directory (1, :) char = ''
    max_buses (1, 1) double = 0
end
assert(activate_matpower());
% root, source, output: char -- isolate new results from earlier experiments.
root = fileparts(mfilename('fullpath'));
source = fullfile(root, 'cases', 'Matpower', 'Base Case');
output = fullfile(root, 'pglib_results');
if ~isempty(results_directory)
    output = results_directory;
else
    % Preserve the original default location for existing commands.
end
if ~isfolder(output)
    mkdir(output);
else
    % Preserve checkpointed results when resuming.
end
% files: struct array
files = dir(fullfile(source, '*.m'));
% permutation: double vector -- small cases provide early end-to-end evidence.
[~, permutation] = sort([files.bytes]);
files = files(permutation);
addpath(source);
for file_index = 1:numel(files)
    % stem, destination: char
    [~, stem] = fileparts(files(file_index).name);
    destination = fullfile(output, stem);
    if (isempty(case_filter) || strcmp(stem, case_filter)) && ~(exclude_sad && endsWith(stem, '__sad')) ...
            && (strcmp(phase, 'export') || isfile(fullfile(destination, 'input.mat')))
        if ~isfolder(destination)
            mkdir(destination);
        else
            % Keep any already completed engine/study checkpoints.
        end
        fprintf('MATPOWER %s %s\n', phase, stem);
        if strcmp(phase, 'export')
            % mpc: struct -- preserve MATPOWER's own interpretation and row mapping.
            mpc = ext2int(loadcase(fullfile(source, files(file_index).name)));
            save(fullfile(destination, 'input.mat'), 'mpc', '-v7');
        else
            if isfile(fullfile(destination, 'input.mat'))
                benchmark_matpower_case(destination, rerun, step_control_trial, max_buses);
            else
                % Independent runs contain only their explicitly selected inputs.
            end
        end
        drawnow;
    else
        % An explicit case filter selects one uploaded case.
    end
end
end

function benchmark_matpower_case(destination, rerun, step_control_trial, max_buses)
% Run each native formulation independently and checkpoint every outcome.
%
% :param destination: Folder containing canonical input and contingency table.
% :param rerun: Replace existing checkpoints after a runner correction.
% :param step_control_trial: Preserve baseline results while testing MIPS settings.
% :param max_buses: Exclusive limit for this run.
arguments
    destination (1, :) char
    rerun (1, 1) logical
    step_control_trial (1, 1) logical
    max_buses (1, 1) double
end
% input, original: struct; studies: cell array of char.
input = load(fullfile(destination, 'input.mat'));
original = input.mpc;
if max_buses > 0 && size(original.bus, 1) >= max_buses
    return;
else
    % The requested model size is eligible.
end
% Keep canonical output rows instead of restoring the source external order.
if isfield(original, 'order')
    original = rmfield(original, 'order');
else
    % No previous ordering metadata remains.
end
% Exclude unsupported AC/DC extensions from the authorized AC-only suite.
if any(isfield(original, {'dcbus', 'dcconv', 'dcbranch', 'busdc', 'convdc', 'branchdc', 'dcline'}))
    fprintf('  Excluded AC/DC case\n');
    return;
else
    % Continue with the complete AC model.
end
studies = {'1a'};
for study_index = 1:numel(studies)
    % study, filename: char; result, mpc, options: struct; started: uint64.
    study = studies{study_index};
    filename = fullfile(destination, ['matpower_' study '.mat']);
    if step_control_trial
        filename = fullfile(destination, ['matpower_' study '_step_control_500.mat']);
    else
        % Keep the established baseline checkpoint name.
    end
    if isfile(filename) && ~rerun
        % Resume without replacing measured results.
    else
        result = struct('status', 'error', 'message', '', 'seconds', NaN, 'success', false);
        mpc = original;
        started = tic;
        try
            if strcmp(study, '1b')
                result.status = 'unsupported';
                result.message = 'Standard MATPOWER DC OPF has no native loss-approximation toggle; AC OPF is a different model.';
            else
                % Leave supplied quadratic costs intact only for study 1c.
                if ~strcmp(study, '1c')
                    for row = 1:size(mpc.gencost, 1)
                        if mpc.gencost(row, 1) == 2 && mpc.gencost(row, 4) > 2
                            mpc.gencost(row, 5:(2 + mpc.gencost(row, 4))) = 0;
                        else
                            % Linear and piecewise-linear source costs are unchanged.
                        end
                    end
                else
                    % Native MATPOWER QP objective, with original coefficients.
                end
                options = mpoption('verbose', 0, 'out.all', 0);
                if step_control_trial
                    options = mpoption(options, 'opf.dc.solver', 'MIPS', ...
                        'mips.step_control', 1, 'mips.max_it', 500);
                else
                    % Preserve baseline solver defaults.
                end
                if strcmp(study, '1d')
                    % contingencies: struct; model, solution: struct.
                    contingencies = load(fullfile(destination, 'contingencies.mat'));
                    if contingencies.security_size > 500000
                        result.status = 'resource_limit';
                        result.message = 'Native extensive N-1 model exceeds 500000 estimated state-equation entries.';
                    else
                        model = loadmd(mpc, 1, loadxgendata([], mpc), [], contingencies.contab);
                        solution = most(model, options);
                        if solution.results.success
                            result = collect_matpower_result(solution.flow(1, 1, 1).mpc);
                            result.message = 'MOST native security-constrained model permits corrective redispatch within default reserve bounds.';
                        else
                            result.status = 'not_solved';
                            result.message = 'MOST did not return a successful secure solution.';
                        end
                    end
                else
                    % solved: struct -- use MATPOWER DC OPF without loss or reserve extensions.
                    solved = rundcopf(mpc, options);
                    result = collect_matpower_result(solved);
                end
            end
        catch failure
            result.status = 'error';
            result.message = getReport(failure, 'basic', 'hyperlinks', 'off');
        end
        result.seconds = toc(started);
        result.step_control = step_control_trial;
        if step_control_trial
            result.max_iterations = 500;
        else
            result.max_iterations = 150;
        end
        save(filename, 'result', '-v7');
        fprintf('  %s: %s (%.3f s)\n', study, result.status, result.seconds);
    end
end
end

function result = collect_matpower_result(solved)
% Normalize a MATPOWER result without dropping native success information.
%
% :param solved: Native result structure in canonical case ordering.
% :return: Numeric benchmark result structure.
arguments
    solved (1, 1) struct
end
arguments (Output)
    result (1, 1) struct
end
result = struct('status', 'not_solved', 'message', '', 'success', logical(solved.success));
% Retain native diagnostics even when the solver does not converge.
result.iterations = NaN;
result.termination_code = NaN;
result.termination_message = '';
if isfield(solved, 'raw')
    result.termination_code = solved.raw.info;
    if isfield(solved.raw.output, 'iterations')
        result.iterations = solved.raw.output.iterations;
    else
        % Some solver interfaces do not expose an iteration count.
    end
    if isfield(solved.raw.output, 'message')
        result.termination_message = solved.raw.output.message;
    else
        % Preserve an explicit empty message if the interface omits it.
    end
else
    % An early failure may have no solver diagnostics.
end
if solved.success
    result.status = 'optimal';
    result.pg = solved.gen(:, 2);
    result.pf = solved.branch(:, 14);
    result.pt = solved.branch(:, 16);
    result.angles = solved.bus(:, 9) * pi / 180;
    result.losses = result.pf + result.pt;
    result.shed = zeros(size(solved.bus, 1), 1);
else
    result.message = 'MATPOWER solver did not converge; do not interpret native arrays as a feasible dispatch.';
end
end
