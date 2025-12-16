from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from flask_wtf import FlaskForm
from wtforms import StringField, DateTimeField, TextAreaField, SelectField, SubmitField, IntegerField
from wtforms.validators import DataRequired, ValidationError, NumberRange
from datetime import datetime
from database import db, Event, Resource, EventResourceAllocation
import json

app = Flask(__name__)
app.config.from_object('config.Config')
db.init_app(app)

# Create tables
with app.app_context():
    db.create_all()

# Forms
class EventForm(FlaskForm):
    title = StringField('Title', validators=[DataRequired()])
    start_time = DateTimeField('Start Time', format='%Y-%m-%dT%H:%M', validators=[DataRequired()])
    end_time = DateTimeField('End Time', format='%Y-%m-%dT%H:%M', validators=[DataRequired()])
    description = TextAreaField('Description')
    submit = SubmitField('Save Event')

class ResourceForm(FlaskForm):
    resource_name = StringField('Resource Name', validators=[DataRequired()])
    resource_type = SelectField('Resource Type', choices=[
        ('room', 'Room'),
        ('instructor', 'Instructor'),
        ('equipment', 'Equipment'),
        ('other', 'Other')
    ], validators=[DataRequired()])
    submit = SubmitField('Save Resource')

class AllocationForm(FlaskForm):
    event_id = SelectField('Event', coerce=int, validators=[DataRequired()])
    resource_id = SelectField('Resource', coerce=int, validators=[DataRequired()])
    quantity = IntegerField('Quantity', validators=[DataRequired(), NumberRange(min=1)], default=1)
    submit = SubmitField('Allocate Resource')

# Conflict detection function
def check_conflicts(event_id, resource_ids, start_time, end_time):
    """Check for resource conflicts"""
    conflicts = []
    
    # Validate time
    if start_time >= end_time:
        return ['Start time must be before end time']
    
    for resource_id in resource_ids:
        # Find all allocations for this resource
        allocations = EventResourceAllocation.query.filter_by(resource_id=resource_id).all()
        
        for allocation in allocations:
            # Skip the current event if editing
            if event_id and allocation.event_id == event_id:
                continue
                
            event = Event.query.get(allocation.event_id)
            if event:
                # Check for overlap
                if (start_time < event.end_time and end_time > event.start_time):
                    conflicts.append({
                        'resource': Resource.query.get(resource_id).resource_name,
                        'conflicting_event': event.title,
                        'conflict_period': f"{event.start_time.strftime('%Y-%m-%d %H:%M')} to {event.end_time.strftime('%Y-%m-%d %H:%M')}"
                    })
    
    return conflicts

# Routes
@app.route('/')
def index():
    return render_template('index.html', Event=Event, Resource=Resource)

# Events Routes
@app.route('/events')
def events():
    events_list = Event.query.order_by(Event.start_time).all()
    return render_template('events.html', events=events_list)

@app.route('/events/add', methods=['GET', 'POST'])
def add_event():
    form = EventForm()
    if form.validate_on_submit():
        conflicts = check_conflicts(None, [], form.start_time.data, form.end_time.data)
        if conflicts:
            flash(f'Time conflict: {conflicts[0]}', 'danger')
            return render_template('add_event.html', form=form)
        
        event = Event(
            title=form.title.data,
            start_time=form.start_time.data,
            end_time=form.end_time.data,
            description=form.description.data
        )
        db.session.add(event)
        db.session.commit()
        flash('Event created successfully!', 'success')
        return redirect(url_for('events'))
    
    return render_template('add_event.html', form=form)

@app.route('/events/edit/<int:event_id>', methods=['GET', 'POST'])
def edit_event(event_id):
    event = Event.query.get_or_404(event_id)
    form = EventForm(obj=event)
    
    if form.validate_on_submit():
        # Get allocated resources for this event
        allocated_resources = [alloc.resource_id for alloc in EventResourceAllocation.query.filter_by(event_id=event_id).all()]
        
        # Check for conflicts with allocated resources
        conflicts = check_conflicts(event_id, allocated_resources, form.start_time.data, form.end_time.data)
        if conflicts:
            conflict_msg = f"Conflict detected: {conflicts[0]['resource']} is already allocated to {conflicts[0]['conflicting_event']} during {conflicts[0]['conflict_period']}"
            flash(conflict_msg, 'danger')
            return render_template('edit_event.html', form=form, event=event)
        
        event.title = form.title.data
        event.start_time = form.start_time.data
        event.end_time = form.end_time.data
        event.description = form.description.data
        db.session.commit()
        flash('Event updated successfully!', 'success')
        return redirect(url_for('events'))
    
    return render_template('edit_event.html', form=form, event=event)

@app.route('/events/delete/<int:event_id>')
def delete_event(event_id):
    event = Event.query.get_or_404(event_id)
    db.session.delete(event)
    db.session.commit()
    flash('Event deleted successfully!', 'success')
    return redirect(url_for('events'))

# Resources Routes
@app.route('/resources')
def resources():
    resources_list = Resource.query.all()
    return render_template('resources.html', resources=resources_list)

@app.route('/resources/add', methods=['GET', 'POST'])
def add_resource():
    form = ResourceForm()
    if form.validate_on_submit():
        resource = Resource(
            resource_name=form.resource_name.data,
            resource_type=form.resource_type.data
        )
        db.session.add(resource)
        db.session.commit()
        flash('Resource created successfully!', 'success')
        return redirect(url_for('resources'))
    
    return render_template('add_resource.html', form=form)

@app.route('/resources/edit/<int:resource_id>', methods=['GET', 'POST'])
def edit_resource(resource_id):
    resource = Resource.query.get_or_404(resource_id)
    form = ResourceForm(obj=resource)
    
    if form.validate_on_submit():
        resource.resource_name = form.resource_name.data
        resource.resource_type = form.resource_type.data
        db.session.commit()
        flash('Resource updated successfully!', 'success')
        return redirect(url_for('resources'))
    
    return render_template('edit_resource.html', form=form, resource=resource)

@app.route('/resources/delete/<int:resource_id>')
def delete_resource(resource_id):
    resource = Resource.query.get_or_404(resource_id)
    db.session.delete(resource)
    db.session.commit()
    flash('Resource deleted successfully!', 'success')
    return redirect(url_for('resources'))

# Allocations Routes
@app.route('/allocations')
def allocations():
    allocations_list = EventResourceAllocation.query.all()
    allocation_data = []
    
    for alloc in allocations_list:
        event = Event.query.get(alloc.event_id)
        resource = Resource.query.get(alloc.resource_id)
        if event and resource:
            allocation_data.append({
                'allocation_id': alloc.allocation_id,
                'event': event,
                'resource': resource,
                'quantity': alloc.quantity
            })
    
    return render_template('allocations.html', allocations=allocation_data)

@app.route('/allocations/add', methods=['GET', 'POST'])
def add_allocation():
    form = AllocationForm()
    
    # Populate dropdowns
    form.event_id.choices = [(e.event_id, e.title) for e in Event.query.order_by(Event.title).all()]
    form.resource_id.choices = [(r.resource_id, f"{r.resource_name} ({r.resource_type})") 
                               for r in Resource.query.order_by(Resource.resource_name).all()]
    
    if form.validate_on_submit():
        event = Event.query.get(form.event_id.data)
        
        # Check for conflicts
        conflicts = check_conflicts(
            event.event_id,
            [form.resource_id.data],
            event.start_time,
            event.end_time
        )
        
        if conflicts:
            conflict_msg = f"Conflict detected: {conflicts[0]['resource']} is already allocated to {conflicts[0]['conflicting_event']} during {conflicts[0]['conflict_period']}"
            flash(conflict_msg, 'danger')
            return render_template('add_allocation.html', form=form)
        
        # Check if allocation already exists
        existing = EventResourceAllocation.query.filter_by(
            event_id=form.event_id.data,
            resource_id=form.resource_id.data
        ).first()
        
        if existing:
            flash('This resource is already allocated to this event!', 'warning')
            return render_template('add_allocation.html', form=form)
        
        allocation = EventResourceAllocation(
            event_id=form.event_id.data,
            resource_id=form.resource_id.data,
            quantity=form.quantity.data
        )
        db.session.add(allocation)
        db.session.commit()
        flash('Resource allocated successfully!', 'success')
        return redirect(url_for('allocations'))
    
    return render_template('add_allocation.html', form=form)

@app.route('/allocations/edit/<int:allocation_id>', methods=['GET', 'POST'])
def edit_allocation(allocation_id):
    allocation = EventResourceAllocation.query.get_or_404(allocation_id)
    form = AllocationForm(obj=allocation)
    
    # Populate dropdowns
    form.event_id.choices = [(e.event_id, e.title) for e in Event.query.order_by(Event.title).all()]
    form.resource_id.choices = [(r.resource_id, f"{r.resource_name} ({r.resource_type})") 
                               for r in Resource.query.order_by(Resource.resource_name).all()]
    
    if form.validate_on_submit():
        # Check for conflicts
        conflicts = check_conflicts(
            form.event_id.data,
            [form.resource_id.data],
            Event.query.get(form.event_id.data).start_time,
            Event.query.get(form.event_id.data).end_time
        )
        
        if conflicts:
            conflict_msg = f"Conflict detected: {conflicts[0]['resource']} is already allocated to {conflicts[0]['conflicting_event']} during {conflicts[0]['conflict_period']}"
            flash(conflict_msg, 'danger')
            return render_template('edit_allocation.html', form=form, allocation=allocation)
        
        allocation.event_id = form.event_id.data
        allocation.resource_id = form.resource_id.data
        allocation.quantity = form.quantity.data
        db.session.commit()
        flash('Allocation updated successfully!', 'success')
        return redirect(url_for('allocations'))
    
    return render_template('edit_allocation.html', form=form, allocation=allocation)

@app.route('/allocations/delete/<int:allocation_id>')
def delete_allocation(allocation_id):
    allocation = EventResourceAllocation.query.get_or_404(allocation_id)
    db.session.delete(allocation)
    db.session.commit()
    flash('Allocation deleted successfully!', 'success')
    return redirect(url_for('allocations'))

# Report Routes
@app.route('/report')
def report():
    return render_template('report.html')

@app.route('/api/report', methods=['POST'])
def generate_report():
    data = request.json
    start_date = datetime.fromisoformat(data['start_date'])
    end_date = datetime.fromisoformat(data['end_date'])
    
    resources = Resource.query.all()
    report_data = []
    
    for resource in resources:
        total_hours = 0
        upcoming_bookings = []
        
        # Get allocations for this resource
        allocations = EventResourceAllocation.query.filter_by(resource_id=resource.resource_id).all()
        
        for alloc in allocations:
            event = Event.query.get(alloc.event_id)
            if event:
                # Check if event is within date range
                if start_date <= event.end_time and end_date >= event.start_time:
                    duration = (event.end_time - event.start_time).total_seconds() / 3600
                    total_hours += duration
                
                # Check if event is upcoming (after now)
                if event.start_time > datetime.now():
                    upcoming_bookings.append({
                        'event_title': event.title,
                        'start_time': event.start_time.strftime('%Y-%m-%d %H:%M'),
                        'end_time': event.end_time.strftime('%Y-%m-%d %H:%M')
                    })
        
        report_data.append({
            'resource_name': resource.resource_name,
            'resource_type': resource.resource_type,
            'total_hours': round(total_hours, 2),
            'upcoming_count': len(upcoming_bookings),
            'upcoming_bookings': upcoming_bookings
        })
    
    return jsonify(report_data)

# API endpoint for conflict checking
@app.route('/api/check_conflicts', methods=['POST'])
def api_check_conflicts():
    data = request.json
    event_id = data.get('event_id')
    resource_ids = data.get('resource_ids', [])
    start_time = datetime.fromisoformat(data['start_time'])
    end_time = datetime.fromisoformat(data['end_time'])
    
    conflicts = check_conflicts(event_id, resource_ids, start_time, end_time)
    return jsonify({'conflicts': conflicts})

if __name__ == '__main__':
    app.run(debug=True)